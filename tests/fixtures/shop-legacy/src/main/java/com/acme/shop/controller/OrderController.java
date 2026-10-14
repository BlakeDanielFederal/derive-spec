package com.acme.shop.controller;

import com.acme.shop.domain.Order;
import com.acme.shop.repository.OrderRepository;
import com.acme.shop.service.OrderService;
import java.util.HashMap;
import java.util.Map;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Controller;
import org.springframework.ui.Model;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestMethod;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.ResponseBody;

@Controller
public class OrderController {

    @Autowired
    private OrderService orderService;

    @Autowired
    private OrderRepository orderRepository;

    @PreAuthorize("hasRole('ROLE_PERMISSION_VIEW_ORDER')")
    @RequestMapping(value = "/orderDetails.do", method = RequestMethod.GET)
    public String orderDetails(@RequestParam("orderId") Long orderId, Model model) {
        model.addAttribute("order", orderRepository.findOne(orderId));
        return "order-details";
    }

    @PreAuthorize("hasRole('ROLE_PERMISSION_PLACE_ORDER')")
    @RequestMapping(value = "/placeOrder.do", method = RequestMethod.POST, produces = {"application/json"})
    public @ResponseBody Object placeOrder(@RequestParam("customerId") String customerId,
            @RequestParam("qty") int qty) {
        Map<String, Object> result = new HashMap<String, Object>();
        try {
            Order order = orderService.placeOrder(customerId, qty);
            result.put("orderId", order.getId());
            result.put("status", "success");
        } catch (IllegalArgumentException e) {
            result.put("status", "error");
            result.put("message", e.getMessage());
        }
        return result;
    }

    @PreAuthorize("hasRole('ROLE_PERMISSION_CANCEL_ORDER')")
    @RequestMapping(value = "/cancelOrder.do", method = RequestMethod.POST)
    public String cancelOrder(@RequestParam("orderId") Long orderId) {
        orderService.cancelOrder(orderId);
        return "redirect:/orderDetails.do?orderId=" + orderId;
    }

    @PreAuthorize("hasRole('ROLE_PERMISSION_LOGGED_IN')")
    @RequestMapping(value = "/orderSummary.do", method = RequestMethod.GET, produces = {"application/json"})
    public @ResponseBody Object orderSummary() {
        Map<String, Object> summary = new HashMap<String, Object>();
        summary.put("count", orderRepository.count());
        return summary;
    }
}
