package io.conduit.web;

import com.fasterxml.jackson.databind.ObjectMapper;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.core.Ordered;
import org.springframework.core.annotation.Order;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Component;
import org.springframework.web.filter.OncePerRequestFilter;
import org.springframework.web.servlet.HandlerMapping;
import org.springframework.web.util.ContentCachingRequestWrapper;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

/**
 * The Rails request log (info level): {@code Started GET "/path" for 127.0.0.1},
 * {@code   Parameters: {...}} with sensitive values masked (RULE-064), and
 * {@code Completed 200 OK in 3ms}. Lines carry the request-id tag (RULE-076).
 */
@Component
@Order(Ordered.HIGHEST_PRECEDENCE + 2)
public class RequestLogging extends OncePerRequestFilter {

    private static final Logger log = LoggerFactory.getLogger("io.conduit.request");

    private final ParameterFilter filter;
    private final ObjectMapper json;

    public RequestLogging(@Value("${conduit.logging.filter-parameters:}") List<String> configured, ObjectMapper json) {
        this.filter = ParameterFilter.withLegacyFragments(configured.stream().filter(s -> !s.isBlank()).toList());
        this.json = json;
    }

    public ParameterFilter parameterFilter() {
        return filter;
    }

    @Override
    protected void doFilterInternal(HttpServletRequest request, HttpServletResponse response, FilterChain chain)
            throws ServletException, IOException {
        long started = System.nanoTime();
        ContentCachingRequestWrapper wrapped = new ContentCachingRequestWrapper(request);
        log.info("Started {} \"{}\" for {}", request.getMethod(), pathWithQuery(request), request.getRemoteAddr());
        try {
            chain.doFilter(wrapped, response);
        } finally {
            Map<String, Object> params = parameters(wrapped);
            if (!params.isEmpty()) {
                log.info("  Parameters: {}", RubyInspect.of(filter.filter(params)));
            }
            int status = response.getStatus();
            HttpStatus known = HttpStatus.resolve(status);
            log.info("Completed {} {} in {}ms", status, known != null ? known.getReasonPhrase() : "",
                    (System.nanoTime() - started) / 1_000_000);
        }
    }

    private static String pathWithQuery(HttpServletRequest request) {
        return request.getQueryString() == null ? request.getRequestURI()
                : request.getRequestURI() + "?" + request.getQueryString();
    }

    @SuppressWarnings("unchecked")
    private Map<String, Object> parameters(ContentCachingRequestWrapper request) {
        Map<String, Object> params = new LinkedHashMap<>();
        request.getParameterMap().forEach((k, v) -> params.put(k, v.length == 1 ? v[0] : List.of(v)));
        byte[] body = request.getContentAsByteArray();
        String type = request.getContentType();
        if (body.length > 0 && type != null && type.contains("json")) {
            try {
                Object parsed = json.readValue(new String(body, StandardCharsets.UTF_8), Object.class);
                if (parsed instanceof Map<?, ?> map) {
                    params.putAll((Map<String, Object>) map);
                } else {
                    params.put("_json", parsed);
                }
            } catch (IOException e) {
                // Unparseable body: Rails fails the request itself; nothing to log here.
            }
        }
        Object vars = request.getAttribute(HandlerMapping.URI_TEMPLATE_VARIABLES_ATTRIBUTE);
        if (vars instanceof Map<?, ?> map) {
            map.forEach((k, v) -> params.put(String.valueOf(k), v));
        }
        return params;
    }

    /** Ruby {@code Hash#inspect} layout, so the log reads like the legacy one. */
    static final class RubyInspect {
        static String of(Object value) {
            if (value instanceof Map<?, ?> map) {
                return map.entrySet().stream()
                        .map(e -> of(String.valueOf(e.getKey())) + "=>" + of(e.getValue()))
                        .collect(Collectors.joining(", ", "{", "}"));
            }
            if (value instanceof List<?> list) {
                return list.stream().map(RubyInspect::of).collect(Collectors.joining(", ", "[", "]"));
            }
            if (value instanceof String s) {
                return "\"" + s.replace("\\", "\\\\").replace("\"", "\\\"") + "\"";
            }
            return value == null ? "nil" : String.valueOf(value);
        }
    }
}
