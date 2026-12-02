export function backfillVisibleTaskOrder(
  order: readonly string[],
  visible: readonly string[],
  reordered: readonly string[]
) {
  // 只回填可见任务原来占用的位置，隐藏任务保留原下标。
  const slots = new Set(visible)
  let index = 0
  return order.map(id => slots.has(id) ? reordered[index++] : id)
}
