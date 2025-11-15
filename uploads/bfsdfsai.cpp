#include <iostream>
#include <queue>
#define MAX_NODES 100 
using namespace std;
int connections[MAX_NODES][MAX_NODES];
int total_nodes; 
void bfs(int startNode) {
    cout << "BFS Sequence: ";
    int visited[MAX_NODES] = {0}; 
    queue<int> q;
    visited[startNode] = 1; 
    q.push(startNode);    
    while (!q.empty()) {
        int node = q.front();
        q.pop();
        cout << node << " ";
        for (int i = 0; i < total_nodes; ++i) {
            if (connections[node][i] == 1 && visited[i] == 0) {
                visited[i] = 1; 
                q.push(i);  
            }
        }
    }
    cout << endl;
}
void dfs_recursive(int node, int visited[]) {
    visited[node] = 1;
    cout << node << " ";
    for (int i = 0; i < total_nodes; ++i) {
        if (connections[node][i] == 1 && visited[i] == 0) {
            dfs_recursive(i, visited);
        }
    }
}
void dfs(int startNode) {
    cout << "DFS Sequence: ";
    int visited[MAX_NODES] = {0}; 
    dfs_recursive(startNode, visited);
    cout << endl;
}

int main() {
    int total_edges;
    cout << "Enter total number of nodes (e.g., 6): ";
    cin >> total_nodes;
    for(int i = 0; i < total_nodes; ++i) {
        for(int j = 0; j < total_nodes; ++j) {
            connections[i][j] = 0;
        }
    }
    cout << "Enter total number of edges (lines): ";
    cin >> total_edges;
    cout << "Enter the " << total_edges << " edges (format: 'node1 node2'):" << endl;
    for (int i = 0; i < total_edges; ++i) {
        int node1, node2;
        cin >> node1 >> node2;
        connections[node1][node2] = 1;
        connections[node2][node1] = 1;
    }
    int start_node;
    cout << "Enter the starting node (e.g., 0): ";
    cin >> start_node;
    cout << "\n--- Results ---" << endl;
    bfs(start_node);
    dfs(start_node);