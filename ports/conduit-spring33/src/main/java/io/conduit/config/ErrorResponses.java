package io.conduit.config;

import io.conduit.common.LegacyServerError;
import jakarta.servlet.RequestDispatcher;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.web.error.ErrorAttributeOptions;
import org.springframework.boot.web.servlet.error.DefaultErrorAttributes;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Component;
import org.springframework.web.HttpRequestMethodNotSupportedException;
import org.springframework.web.context.request.RequestAttributes;
import org.springframework.web.context.request.WebRequest;
import org.springframework.web.servlet.NoHandlerFoundException;
import org.springframework.web.servlet.resource.NoResourceFoundException;

import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/**
 * The body of an error response rendered by the container.
 *
 * <ul>
 *   <li>Production (RULE-058, {@code conduit.errors.detailed=false}): Rails' public exceptions
 *       app for an API request, {@code {"status":500,"error":"Internal Server Error"}} - no
 *       exception, message or trace.</li>
 *   <li>Development / test (RULE-073, {@code conduit.errors.detailed=true}): the API-format debug
 *       report of ActionDispatch::DebugExceptions, {@code {status, error, exception, traces}};
 *       an unrouted request reads {@code #<ActionController::RoutingError: No route matches [GET] "/x">}.</li>
 * </ul>
 */
@Component
public class ErrorResponses extends DefaultErrorAttributes {

    private final boolean detailed;

    public ErrorResponses(@Value("${conduit.errors.detailed:false}") boolean detailed) {
        this.detailed = detailed;
    }

    @Override
    public Map<String, Object> getErrorAttributes(WebRequest request, ErrorAttributeOptions options) {
        int status = status(request);
        Map<String, Object> body = new LinkedHashMap<>();
        body.put("status", status);
        HttpStatus known = HttpStatus.resolve(status);
        body.put("error", known != null ? known.getReasonPhrase() : "Unknown");
        if (detailed) {
            Throwable error = unwrap(getError(request));
            body.put("exception", inspect(request, status, error));
            body.put("traces", traces(error));
        }
        return body;
    }

    /** The exception the application raised, not the servlet container's wrapper around it. */
    private static Throwable unwrap(Throwable error) {
        Throwable e = error;
        while (e instanceof jakarta.servlet.ServletException && e.getCause() != null) {
            e = e.getCause();
        }
        return e;
    }

    private static int status(WebRequest request) {
        Object code = request.getAttribute(RequestDispatcher.ERROR_STATUS_CODE, RequestAttributes.SCOPE_REQUEST);
        return code instanceof Integer i ? i : 500;
    }

    /** Ruby {@code exception.inspect}. */
    private static String inspect(WebRequest request, int status, Throwable error) {
        if (status == 404 && (error == null || error instanceof NoResourceFoundException
                || error instanceof NoHandlerFoundException || error instanceof HttpRequestMethodNotSupportedException)) {
            Object uri = request.getAttribute(RequestDispatcher.ERROR_REQUEST_URI, RequestAttributes.SCOPE_REQUEST);
            Object method = request.getAttribute("io.conduit.request.method", RequestAttributes.SCOPE_REQUEST);
            return "#<ActionController::RoutingError: No route matches [" + (method != null ? method : "GET") + "] \""
                    + (uri != null ? uri : "") + "\">";
        }
        if (error == null) {
            return "#<StandardError: " + (HttpStatus.resolve(status) != null ? HttpStatus.resolve(status).getReasonPhrase() : status) + ">";
        }
        if (error instanceof LegacyServerError && String.valueOf(error.getMessage()).startsWith("undefined method")) {
            // The Ruby error legacy raises at that point (a method called on nil).
            return "#<NoMethodError: " + error.getMessage() + ">";
        }
        return "#<" + error.getClass().getName() + ": " + error.getMessage() + ">";
    }

    private static Map<String, Object> traces(Throwable error) {
        List<Map<String, Object>> application = new ArrayList<>();
        List<Map<String, Object>> framework = new ArrayList<>();
        List<Map<String, Object>> full = new ArrayList<>();
        if (error != null) {
            int id = 0;
            int objectId = System.identityHashCode(error);
            for (StackTraceElement frame : error.getStackTrace()) {
                Map<String, Object> entry = new LinkedHashMap<>();
                entry.put("exception_object_id", objectId);
                entry.put("id", id++);
                entry.put("trace", frame.toString());
                (frame.getClassName().startsWith("io.conduit.") ? application : framework).add(entry);
                full.add(entry);
            }
        }
        Map<String, Object> traces = new LinkedHashMap<>();
        traces.put("Application Trace", application);
        traces.put("Framework Trace", framework);
        traces.put("Full Trace", full);
        return traces;
    }
}
