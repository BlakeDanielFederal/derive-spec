package io.conduit.web;

import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.slf4j.MDC;
import org.springframework.core.Ordered;
import org.springframework.core.annotation.Order;
import org.springframework.stereotype.Component;
import org.springframework.web.filter.OncePerRequestFilter;

import java.io.IOException;
import java.util.UUID;

/**
 * ActionDispatch::RequestId (RULE-076): every request gets an id - the incoming X-Request-Id with
 * every character outside {@code [A-Za-z0-9_\-@]} removed and cut to 255 characters, or a fresh
 * UUID when that leaves nothing - echoed in the X-Request-Id response header and put in the
 * logging context ({@code request_id}) so each log line written for the request is tagged with it.
 */
@Component
@Order(Ordered.HIGHEST_PRECEDENCE)
public class RequestIdFilter extends OncePerRequestFilter {

    public static final String HEADER = "X-Request-Id";
    public static final String MDC_KEY = "request_id";
    public static final String ATTRIBUTE = "io.conduit.request.id";

    @Override
    protected void doFilterInternal(HttpServletRequest request, HttpServletResponse response, FilterChain chain)
            throws ServletException, IOException {
        String id = requestId(request.getHeader(HEADER));
        request.setAttribute(ATTRIBUTE, id);
        request.setAttribute("io.conduit.request.method", request.getMethod());
        response.setHeader(HEADER, id);
        MDC.put(MDC_KEY, id);
        try {
            chain.doFilter(request, response);
        } finally {
            MDC.remove(MDC_KEY);
        }
    }

    static String requestId(String incoming) {
        if (incoming != null && !incoming.isBlank()) {
            String cleaned = incoming.replaceAll("[^A-Za-z0-9_\\-@]", "");
            cleaned = cleaned.length() > 255 ? cleaned.substring(0, 255) : cleaned;
            // Rails: request_id.presence -> gsub; an id that cleans to "" stays "" (not regenerated).
            return cleaned;
        }
        return UUID.randomUUID().toString();
    }
}
