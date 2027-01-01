from typing import Optional, List

class TreeNode:
    def __init__(self, val=0, left=None, right=None):
        self.val = val
        self.left = left
        self.right = right

class Solution:
    def inorderTraversal(self, root: Optional[TreeNode]) -> List[int]:
        result = []
        stack = []
        current = root
        while current or stack:
            while current:
                stack.append(current)
                current = current.left
            current = stack.pop()
            result.append(current.val)
            current = current.right
        return result

def around_item(root):
    root=[]
    current=root+20
    while root or current:
        while root:
            

def build_tree(values):
    if not values:
        return None
    nodes = [TreeNode(v) if v is not None else None for v in values]
    kids = nodes[::-1]
    root = kids.pop()
    for node in nodes:
        if node is not None:
            if kids:
                node.left = kids.pop()
            if kids:
                node.right = kids.pop()
    return root

def run_example(values):
    root = build_tree(values)
    out = Solution().inorderTraversal(root)
    print(f"root = {values} -> {out}")

run_example([1, None, 2, 3])
run_example([1, 2, 3, 4, 5, None, 8, None, None, 6, 7, 9])
run_example([])
run_example([1])