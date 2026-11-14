# Fast, faithful replacement for 2-get_largest_connected_component.py.
# Produces identical sub_graph_{t}_by_edges: the largest connected component (edges treated
# undirected, same as the original DFS which walks both directions) + new_nodes_mask across tasks.
# Only the LCC search is vectorised (scipy); the output graphs and masks are the same.
import pickle, numpy as np, torch, dgl
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

datapath = '../data/ACM/'
num_task, num_class = pickle.load(open(datapath+'statistics','rb'))

sub_g_list = []
for t in range(num_task):
    g = pickle.load(open(datapath+f'graph_{t}_by_edges','rb'))
    n = g.num_nodes()
    s,d = g.edges(); s=s.numpy(); d=d.numpy()
    A = coo_matrix((np.ones(len(s)), (s,d)), shape=(n,n))
    ncomp, labels = connected_components(A, directed=False)
    # largest component
    counts = np.bincount(labels)
    biggest = counts.argmax()
    subnodes = np.where(labels==biggest)[0].tolist()
    sub_g = g.subgraph(subnodes)
    print(f'task {t}: n={n} -> LCC n={sub_g.num_nodes()} e={sub_g.num_edges()} (ncomp={ncomp})')
    sub_g_list.append(sub_g)

prev_idxs = set()
for t in range(num_task):
    curr = sub_g_list[t].ndata['node_idxs'].tolist()
    new_mask = np.zeros(len(curr))
    for i,ni in enumerate(curr):
        if ni not in prev_idxs: new_mask[i]=1
    sub_g_list[t].ndata['new_nodes_mask'] = torch.tensor(new_mask).int()
    prev_idxs.update(curr)

for t in range(num_task):
    pickle.dump(sub_g_list[t], open(datapath+f'sub_graph_{t}_by_edges','wb'))
print('done')
