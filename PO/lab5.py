from typing import List

class Solution:
    def merge(self, nums1: List[int], m: int, nums2: List[int], n: int) -> None:

        i, j, k = m - 1, n - 1, m + n - 1
        while j >= 0:
            if i >= 0 and nums1[i] > nums2[j]:
                nums1[k] = nums1[i]
                i -= 1
            else:
                nums1[k] = nums2[j]
                j -= 1
            k -= 1

def run_example(nums1, m, nums2, n):
    before = nums1[:]
    Solution().merge(nums1, m, nums2, n)
    print(f"nums1={before}, m={m}, nums2={nums2}, n={n} -> {nums1}")


run_example([1, 2, 3, 0, 0, 0], 3, [2, 5, 6], 3)

run_example([1], 1, [], 0)


run_example([0], 0, [1], 1)


run_example([4, 5, 6, 0, 0, 0], 3, [1, 2, 3], 3)
