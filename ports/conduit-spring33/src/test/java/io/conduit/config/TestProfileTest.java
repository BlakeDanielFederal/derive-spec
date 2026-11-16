package io.conduit.config;

import io.conduit.common.Deprecations;
import io.conduit.mail.ApplicationMailer;
import io.conduit.mail.MailDelivery;
import io.conduit.mail.MailMessage;
import io.conduit.support.ApiTest;
import jakarta.servlet.ServletException;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.mock.mockito.SpyBean;
import org.springframework.boot.test.system.CapturedOutput;
import org.springframework.boot.test.system.OutputCaptureExtension;
import org.springframework.cache.CacheManager;
import org.springframework.cache.support.NoOpCacheManager;
import org.springframework.mail.javamail.JavaMailSender;
import org.springframework.test.web.servlet.MvcResult;

import java.util.List;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatCode;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;

/** The test profile (test environment policy). */
@ExtendWith(OutputCaptureExtension.class)
class TestProfileTest extends ApiTest {

    @Autowired
    CacheManager cacheManager;

    @Autowired
    MailDelivery delivery;

    @Autowired
    Deprecations deprecations;

    @SpyBean
    JavaMailSender smtp;

    // RULE-062 Exception during a test request: raised, not rendered
    @Test
    void exceptionIsRaisedRatherThanRendered() {
        assertThatThrownBy(() -> mvc.perform(get("/api/profiles/nobody")))
                .isInstanceOf(ServletException.class)
                .hasRootCauseMessage("undefined method `username' for nil");
    }

    // RULE-062 Request without forgery token
    @Test
    void noForgeryProtection() throws Exception {
        MvcResult created = perform(jsonBody(post("/api/users"),
                "{\"user\":{\"username\":\"bob\",\"email\":\"bob@example.com\",\"password\":\"secret123\"}}"));
        assertThat(created.getResponse().getStatus()).isNotEqualTo(403).isLessThan(300);
    }

    // RULE-062 Cache write in tests: the null store retains nothing
    @Test
    void nullCacheStore() {
        assertThat(cacheManager).isInstanceOf(NoOpCacheManager.class);
        var cache = cacheManager.getCache("anything");
        cache.put("k", "v");
        assertThat(cache.get("k")).isNull();
    }

    // RULE-063 Mail sent in tests
    @Test
    void mailIsCapturedNotDelivered() {
        delivery.deliveries().clear();
        class Probe extends ApplicationMailer {
            MailMessage build() {
                return mail(null, List.of("someone@example.com"), "Welcome", "<p>Hi</p>", "Hi");
            }
        }
        MailMessage mail = new Probe().build();
        delivery.deliver(mail);
        assertThat(delivery.method()).isEqualTo("test");
        assertThat(delivery.deliveries()).containsExactly(mail);
        verify(smtp, never()).send(any(jakarta.mail.internet.MimeMessage.class));
    }

    // RULE-004 Static file requested in tests
    @Test
    void staticFileHasOneHourPublicCacheHeader() throws Exception {
        MvcResult robots = perform(get("/robots.txt"));
        assertThat(robots.getResponse().getStatus()).isEqualTo(200);
        assertThat(robots.getResponse().getHeader("Cache-Control")).isEqualTo("max-age=3600, public");
    }

    // RULE-081 Deprecation fires in tests
    @Test
    void deprecationGoesToStderr(CapturedOutput output) {
        assertThat(deprecations.behavior()).isEqualTo("stderr");
        assertThat(deprecations.disallowed()).isEmpty();
        assertThatCode(() -> deprecations.warn("test-probe-deprecation")).doesNotThrowAnyException();
        assertThat(output.getErr()).contains("DEPRECATION WARNING: test-probe-deprecation");
        assertThat(output.getOut()).doesNotContain("test-probe-deprecation");
    }
}
