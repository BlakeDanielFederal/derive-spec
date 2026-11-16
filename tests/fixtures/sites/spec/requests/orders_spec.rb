describe "orders" do
  it "shows" do
    get "orders/1"
    expect(response).to be_ok
  end
end
