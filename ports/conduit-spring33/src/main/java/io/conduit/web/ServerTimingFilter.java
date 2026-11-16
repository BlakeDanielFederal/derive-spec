package io.conduit.web;

import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.core.Ordered;
import org.springframework.core.annotation.Order;
import org.springframework.stereotype.Component;
import org.springframework.web.filter.OncePerRequestFilter;
import org.springframework.web.util.ContentCachingResponseWrapper;

import java.io.IOException;
import java.util.Locale;

/**
 * Development only (RULE-073, legacy {@code config.server_timing = true}): every response carries a
 * Server-Timing header with the time spent handling the request. Off unless
 * {@code conduit.web.server-timing=true} (the dev profile).
 */
@Component
@Order(Ordered.HIGHEST_PRECEDENCE + 1)
@ConditionalOnProperty(name = "conduit.web.server-timing", havingValue = "true")
public class ServerTimingFilter extends OncePerRequestFilter {

    public static final String HEADER = "Server-Timing";

    @Override
    protected boolean shouldNotFilterErrorDispatch() {
        return false;
    }

    @Override
    protected void doFilterInternal(HttpServletRequest request, HttpServletResponse response, FilterChain chain)
            throws ServletException, IOException {
        long started = System.nanoTime();
        ContentCachingResponseWrapper buffered = new ContentCachingResponseWrapper(response);
        try {
            chain.doFilter(request, buffered);
        } finally {
            if (!response.isCommitted()) {
                double ms = (System.nanoTime() - started) / 1_000_000.0;
                response.setHeader(HEADER, String.format(Locale.ROOT, "process_action.action_controller;dur=%.2f", ms));
            }
            buffered.copyBodyToResponse();
        }
    }
}
