package com.acme.shop.controller;

import com.acme.shop.repository.InvoiceRepository;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.stereotype.Controller;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestMethod;
import org.springframework.web.bind.annotation.ResponseBody;

/** No @PreAuthorize here: access is controlled only by the /admin/** rule in spring-security.xml. */
@Controller
@RequestMapping("/admin")
public class AdminController {

    @Autowired
    private InvoiceRepository invoiceRepository;

    @RequestMapping(value = "/purgeInvoices.do", method = RequestMethod.POST)
    public @ResponseBody String purgeInvoices() {
        invoiceRepository.deleteAll();
        return "purged";
    }
}
