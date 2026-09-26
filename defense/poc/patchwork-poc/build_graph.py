"""
build_graph.py
Walks a Python repo, parses every .py file with tree-sitter, extracts
function/class definitions and call relationships, and builds a directed
networkx graph. Saves it to graph.json for the next script.

Usage: python build_graph.py <path_to_repo>
"""
import sys, os, json
import networkx as nx
from tree_sitter import Language, Parser
import tree_sitter_python as tspython

PY_LANGUAGE = Language(tspython.language())
parser = Parser(PY_LANGUAGE)

def qualified_name(module_path, name_stack):
    return ".".join([module_path] + name_stack)

def module_name_from_path(repo_root, file_path):
    rel = os.path.relpath(file_path, repo_root)
    rel = rel[:-3] if rel.endswith(".py") else rel
    return rel.replace(os.sep, ".")

def extract_calls(node, source_bytes):
    calls = []
    stack = [node]
    while stack:
        n = stack.pop()
        if n.type == "call":
            fn_node = n.child_by_field_name("function")
            if fn_node is not None:
                text = source_bytes[fn_node.start_byte:fn_node.end_byte].decode("utf-8", errors="ignore")
                calls.append(text.split(".")[-1])
        stack.extend(n.children)
    return calls

def walk_defs(node, source_bytes, module, name_stack, graph, file_path, repo_root):
    for child in node.children:
        if child.type in ("function_definition", "class_definition"):
            name_node = child.child_by_field_name("name")
            name = source_bytes[name_node.start_byte:name_node.end_byte].decode("utf-8")
            qname = qualified_name(module, name_stack + [name])
            rel_file = os.path.relpath(file_path, repo_root).replace(os.sep, "/")
            graph.add_node(qname, kind="function" if child.type == "function_definition" else "class",
                            file=rel_file, lineno=child.start_point[0] + 1)
            if child.type == "function_definition":
                for called_short_name in extract_calls(child, source_bytes):
                    graph.add_edge(qname, called_short_name, kind="calls")
            walk_defs(child, source_bytes, module, name_stack + [name], graph, file_path, repo_root)
        else:
            walk_defs(child, source_bytes, module, name_stack, graph, file_path, repo_root)

def resolve_short_edges(graph):
    short_to_qualified = {}
    for n, data in graph.nodes(data=True):
        if data.get("kind") in ("function", "class"):
            short_to_qualified.setdefault(n.split(".")[-1], []).append(n)
    new_edges = []
    placeholder_nodes = set()
    for u, v, data in graph.edges(data=True):
        if graph.nodes[v].get("kind") is None:
            placeholder_nodes.add(v)
            candidates = short_to_qualified.get(v, [])
            if len(candidates) == 1:
                new_edges.append((u, candidates[0], data))
    for u, v, data in new_edges:
        graph.add_edge(u, v, **data)
    graph.remove_nodes_from(placeholder_nodes)
    return graph

def build_graph(repo_root):
    graph = nx.DiGraph()
    for dirpath, dirnames, filenames in os.walk(repo_root):
        dirnames[:] = [d for d in dirnames if d not in (".git", "venv", "__pycache__", "node_modules")]
        for fn in filenames:
            if not fn.endswith(".py"):
                continue
            file_path = os.path.join(dirpath, fn)
            module = module_name_from_path(repo_root, file_path)
            with open(file_path, "rb") as f:
                source_bytes = f.read()
            try:
                tree = parser.parse(source_bytes)
            except Exception as e:
                print(f"  [skip] {file_path}: {e}")
                continue
            walk_defs(tree.root_node, source_bytes, module, [], graph, file_path, repo_root)
    resolve_short_edges(graph)
    return graph

if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("Usage: python build_graph.py <path_to_repo>")
        sys.exit(1)
    repo_root = os.path.normpath(sys.argv[1])
    print(f"Parsing {repo_root} ...")
    g = build_graph(repo_root)
    print(f"Graph built: {g.number_of_nodes()} nodes, {g.number_of_edges()} edges")
    data = nx.node_link_data(g, edges="edges")
    with open("graph.json", "w", newline="\n") as f:
        json.dump(data, f, indent=2)
    print("Saved graph.json")