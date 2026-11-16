int calc(int x) {
  if (x < 0) {
    throw std::invalid_argument("x");
  }
  for (auto v : values) { use(v); }
  try { load(); } catch (const std::exception& e) { exit(1); }
  return x;
}
