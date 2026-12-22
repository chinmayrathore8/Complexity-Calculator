import type { LanguageId } from './types'

export const SAMPLE_SNIPPETS: Record<Exclude<LanguageId, 'auto'>, string> = {
  python: `def two_sum_sorted(nums, target):
    nums.sort()
    left, right = 0, len(nums) - 1
    while left < right:
        s = nums[left] + nums[right]
        if s == target:
            return [left, right]
        elif s < target:
            left += 1
        else:
            right -= 1
    return []`,
  javascript: `function hasDuplicatePair(arr) {
  for (let i = 0; i < arr.length; i++) {
    for (let j = i + 1; j < arr.length; j++) {
      if (arr[i] === arr[j]) {
        return true;
      }
    }
  }
  return false;
}`,
  typescript: `function binarySearch(nums: number[], target: number): number {
  let low = 0;
  let high = nums.length - 1;
  while (low <= high) {
    const mid = Math.floor((low + high) / 2);
    if (nums[mid] === target) return mid;
    if (nums[mid] < target) low = mid + 1;
    else high = mid - 1;
  }
  return -1;
}`,
  cpp: `#include <algorithm>
#include <vector>

bool containsDuplicate(std::vector<int>& nums) {
    std::sort(nums.begin(), nums.end());
    for (size_t i = 1; i < nums.size(); ++i) {
        if (nums[i] == nums[i - 1]) return true;
    }
    return false;
}`,
  c: `#include <stdio.h>

int sumPairs(int arr[], int n) {
    int total = 0;
    for (int i = 0; i < n; i++) {
        for (int j = 0; j < n; j++) {
            total += arr[i] + arr[j];
        }
    }
    return total;
}`,
  go: `package main

import "sort"

func findMinDiff(nums []int) int {
    sort.Ints(nums)
    best := nums[1] - nums[0]
    for i := 2; i < len(nums); i++ {
        if d := nums[i] - nums[i-1]; d < best {
            best = d
        }
    }
    return best
}`,
  rust: `fn fib(n: u32) -> u32 {
    if n <= 1 {
        return n;
    }
    fib(n - 1) + fib(n - 2)
}`,
}
