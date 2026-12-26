var m = {}
for ch in lower(read_input()?) {
  if is_letter(ch) { m = update(m, ch, 0, fn(v) { v + 1 }) }
}
let ks = sort_by(sort(keys(m)), fn(k) { 0 - m[k] })
for k in ks { print(k, m[k]) }
