int calc(int x) {
  /* if (x < 0) abort(); */
  if (x < 0) {
    abort();
  }
  while (x > 10) { x--; }
  switch (x) {
    case 1: break;
    default: break;
  }
  return x > 5 ? 1 : 0;
}
