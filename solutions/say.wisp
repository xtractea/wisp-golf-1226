let ls = read_lines()?
var s = ls[0]
let n = parse_int(ls[1])?
for k in range(n) {
  print(s)
  var o = ""
  var c = 1
  for i in range(1, len(s)) {
    if s[i] == s[i - 1] { c = c + 1 } else { o = o + "{c}" + s[i - 1]; c = 1 }
  }
  s = o + "{c}" + s[len(s) - 1]
}
