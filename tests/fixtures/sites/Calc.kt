fun calc(x: Int): Int {
    // if (x < 0) throw Bad()
    if (x < 0) {
        throw IllegalArgumentException("x")
    }
    val fee = if (x > 10) 1 else 2
    when (x) {
        1 -> one()
        else -> other()
    }
    for (v in values) { use(v) }
    try { load() } catch (e: IOException) { retry() }
    return x
}
