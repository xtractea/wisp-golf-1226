var s = 0
var b = 0
for l in read_lines()? {
  match parse_int(l) {
    ok(v) => { s = s + v }
    err(e) => { b = b + 1 }
  }
}
print("{s} {b}")
