"""Kindle preprocessing — a faithful, DGL-free port of TACO's
kindle-data-preprocessing/{1-build_graph, 2-get_largest_connected_component,
3-generate_random_masks}.py.

Output: data/kindle/statistics, data/kindle/task_{t}.pt, data/kindle/masks_seed_{r}.pt
Each task file is a dict with
    x            [N, F]  bag-of-words title features (float)
    y            [N]     category label
    edge_index   [2, E]  undirected (both directions), de-duplicated, no self loops
    node_idxs    [N]     global book id
    new_nodes_mask [N]   1 if the node has not appeared in any previous task
"""
import argparse
import gzip
import json
import os
import random
from collections import defaultdict

import numpy as np
import torch
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

try:
    from nltk.tokenize import word_tokenize
    word_tokenize("warm up")
except Exception:  # punkt not available -> same behaviour on titles for our purposes
    import re
    _tok = re.compile(r"\w+|[^\w\s]")
    def word_tokenize(text):
        return _tok.findall(text)

parser = argparse.ArgumentParser()
parser.add_argument("--raw", default="../raw-data/meta_Kindle_Store.json.gz")
parser.add_argument("--out", default="data/kindle")
parser.add_argument("--num_seeds", type=int, default=10)
args = parser.parse_args()
os.makedirs(args.out, exist_ok=True)

# ---------------------------------------------------------------- step 1
data = []
with gzip.open(args.raw) as f:
    for l in f:
        data.append(json.loads(l.strip()))
print("products:", len(data))

token_dic = defaultdict(int)
title_tokens = {}
for k, book in enumerate(data):
    if book.get("title", "") != "":
        toks = word_tokenize(book["title"])
        title_tokens[k] = toks
        for token in toks:
            token_dic[token.lower()] += 1
token_idx = {}
for token in token_dic:
    if 1000 < token_dic[token] < 30000:
        token_idx[token] = len(token_idx)

category_dic = defaultdict(int)
for book in data:
    if book.get("title", "") != "" and book.get("category", []) != []:
        for category in book["category"]:
            category_dic[category] += 1
category_idx = {}
for category in category_dic:
    if 15000 < category_dic[category] < 100000:
        category_idx[category] = len(category_idx)
print("vocab:", len(token_idx), "classes:", len(category_idx), list(category_idx))

target_years = [2012, 2013, 2014, 2015, 2016]
start_year = target_years[0]
num_task, num_class = len(target_years), len(category_idx)
torch.save((num_task, num_class), os.path.join(args.out, "statistics"))


def get_feature(k):
    feature = np.zeros(len(token_idx), dtype=np.float32)
    for token in title_tokens[k]:
        j = token_idx.get(token.lower())
        if j is not None:
            feature[j] += 1
    return feature


def pub_year(book):
    d = book.get("details", {})
    if isinstance(d, dict) and d.get("Publication Date:"):
        try:
            return int(d["Publication Date:"].split(", ")[-1])
        except ValueError:
            return None
    return None


all_books = {}
book_year_id = [set() for _ in range(num_task)]
for k, book in enumerate(data):
    if book.get("title", "") == "":
        continue
    year = pub_year(book)
    if year is None:
        continue
    year_idx = max(year - start_year, 0)
    if year_idx >= num_task:
        continue
    for category in book.get("category", []):
        if category in category_idx:
            all_books[book["asin"]] = {
                "year": year, "feature": get_feature(k), "label": category_idx[category],
                "related_books": set(book.get("also_view", [])) | set(book.get("also_buy", [])),
            }
            book_year_id[year_idx].add(book["asin"])
            break
del data
id2idx = {b: i for i, b in enumerate(all_books)}


def build_task_graph(year_idx):
    # identical node ordering to TACO: new books of the year first, then related older books
    id2idx_t = {}
    for book_id in sorted(book_year_id[year_idx]):
        id2idx_t[book_id] = len(id2idx_t)
    num_new = len(id2idx_t)
    src, dst = [], []
    for book_id in sorted(book_year_id[year_idx]):
        for rel_id in all_books[book_id]["related_books"]:
            if rel_id in all_books and all_books[rel_id]["year"] <= year_idx + start_year:
                if rel_id not in id2idx_t:
                    id2idx_t[rel_id] = len(id2idx_t)
                src.append(id2idx_t[book_id]); dst.append(id2idx_t[rel_id])
    n = len(id2idx_t)
    inv = [None] * n
    for b, i in id2idx_t.items():
        inv[i] = b
    x = np.stack([all_books[b]["feature"] for b in inv])
    y = np.array([all_books[b]["label"] for b in inv])
    node_idxs = np.array([id2idx[b] for b in inv])
    src, dst = np.array(src), np.array(dst)
    return n, num_new, x, y, node_idxs, src, dst


# ---------------------------------------------------------------- step 2 (largest CC)
tasks = []
prev_idxs = set()
for t in range(num_task):
    n, num_new, x, y, node_idxs, src, dst = build_task_graph(t)
    keep = src != dst
    src, dst = src[keep], dst[keep]
    A = coo_matrix((np.ones(len(src)), (src, dst)), shape=(n, n)).tocsr()
    A = ((A + A.T) > 0).astype(np.float32)
    _, lab = connected_components(A, directed=False)
    big = np.bincount(lab).argmax()
    sub = np.where(lab == big)[0]
    As = A[sub][:, sub].tocoo()
    ei = np.stack([As.row, As.col])
    new_mask = np.array([0 if node_idxs[i] in prev_idxs else 1 for i in sub], dtype=np.int64)
    prev_idxs.update(node_idxs[sub].tolist())
    g = {
        "x": torch.tensor(x[sub]), "y": torch.tensor(y[sub]).long(),
        "edge_index": torch.tensor(ei).long(), "node_idxs": torch.tensor(node_idxs[sub]).long(),
        "new_nodes_mask": torch.tensor(new_mask),
    }
    torch.save(g, os.path.join(args.out, f"task_{t}.pt"))
    tasks.append(g)
    print(f"task {t}: nodes={len(sub)} (new={new_mask.sum()}) undirected_edges={ei.shape[1] // 2} "
          f"class_hist={np.bincount(y[sub][new_mask == 1], minlength=num_class).tolist()}")

# ---------------------------------------------------------------- step 3 (random masks)
train_ratio, valid_ratio = 0.3, 0.2
for run in range(args.num_seeds):
    random.seed(run)
    masks = []
    for g in tasks:
        n = g["x"].shape[0]
        new_node_idxs = g["new_nodes_mask"].nonzero().view(-1)
        nn_ = len(new_node_idxs)
        perm = list(range(nn_)); random.shuffle(perm); perm = torch.tensor(perm)
        n_tr, n_va = int(train_ratio * nn_), int(valid_ratio * nn_)
        tr, va, te = (torch.zeros(n, dtype=torch.bool) for _ in range(3))
        tr[new_node_idxs[perm[:n_tr]]] = True
        va[new_node_idxs[perm[n_tr:n_tr + n_va]]] = True
        te[new_node_idxs[perm[n_tr + n_va:]]] = True
        masks.append((tr, va, te))
    torch.save(masks, os.path.join(args.out, f"masks_seed_{run}.pt"))
print("done")
