@RestController
class Orders {
  @GetMapping
  List<Order> all() { return repo.all(); }

  @Path("/orders/{id}")
  Order one(int id) {
    // if (id < 0) { throw new Bad(); }
    String hint = "if (id < 0) {";
    if (id < 0 && id != -1) {
      throw new Bad();
    } else if (id == 0) {
      return null;
    }
    while (pending()) { step(); }
    for (Order o : repo.all()) { log(o); }
    switch (kind) {
      case 1: break;
      default: break;
    }
    int fee = id > 10 ? 1 : 2;
    try { load(id); } catch (IOException e) { retry(); }
    return repo.find(id);
  }
}
