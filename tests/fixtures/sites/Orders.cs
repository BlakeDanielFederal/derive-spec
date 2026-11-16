[ApiController]
public class OrdersController {
  [HttpGet("{id}")]
  public Order One(int id) {
    // if (id < 0) throw new Bad();
    if (id < 0) {
      throw new BadRequest();
    }
    foreach (var o in all) { }
    var fee = id > 10 ? 1 : 2;
    var label = id switch { 1 => "one", _ => "many" };
    try { Load(id); } catch (IOException) { throw; }
    return Find(id);
  }
}
class Program {
  static void Main() {
    app.MapPost("/orders", Create);
    app.MapGet("health", Health);
  }
}
