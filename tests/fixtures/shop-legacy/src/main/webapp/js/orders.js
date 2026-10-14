/* Order page behaviour (jQuery). */
function placeOrder() {
    var qty = parseInt($('#qty').val(), 10);
    if (isNaN(qty) || qty < 1) {
        alert('Please enter a quantity');
        return;
    }
    if (qty > 100) {
        alert('You can order at most 100 items');
        return;
    }
    $.ajax({
        url: 'placeOrder.do',
        type: 'POST',
        data: { customerId: $('#customerId').val(), qty: qty },
        success: function (result) {
            if (result.status === 'error') {
                alert(result.message);
            } else {
                window.location = 'orderDetails.do?orderId=' + result.orderId;
            }
        }
    });
}
