@Controller("orders")
export class OrdersController {
  @Get(":id")
  find(id: string): Order {
    if (!id) {
      throw new NotFoundException();
    }
    return this.repo.find(id);
  }

  @Cacheable("orders")
  list(): Order[] {
    return this.repo.all();
  }
}
