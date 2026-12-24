export function quote(order, stock) {
  if (order.units <= 0) {
    throw new RangeError("units")
  }
  const total = order.units * order.price
  if (stock() < order.units) {
    return "backorder"
  }
  if (order.member) {
    return total - Math.floor(total / 10)
  }
  return total
}
