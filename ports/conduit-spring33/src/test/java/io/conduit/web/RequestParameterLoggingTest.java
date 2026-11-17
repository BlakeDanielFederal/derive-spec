package io.conduit.web;

import io.conduit.support.ApiTest;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.springframework.boot.test.system.CapturedOutput;
import org.springframework.boot.test.system.OutputCaptureExtension;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;

/** RULE-064 through the real request log: sensitive values never reach the log. */
@ExtendWith(OutputCaptureExtension.class)
class RequestParameterLoggingTest extends ApiTest {

    // RULE-064 Password parameter / Non-sensitive parameter
    @Test
    void passwordIsFilteredInTheRequestLog(CapturedOutput output) throws Exception {
        perform(jsonBody(post("/api/users"),
                "{\"user\":{\"username\":\"alice\",\"email\":\"alice@example.com\",\"password\":\"hunter2-secret-value\"}}"));
        assertThat(output.getOut())
                .contains("Parameters: {\"user\"=>{\"username\"=>\"alice\", \"email\"=>\"alice@example.com\", \"password\"=>\"[FILTERED]\"}}")
                .doesNotContain("hunter2-secret-value");
    }

    // RULE-064 Partial name match (query string)
    @Test
    void partialNamesAreFilteredInTheRequestLog(CapturedOutput output) throws Exception {
        perform(get("/api/tags").param("api_key", "k-123-sensitive").param("password_confirmation", "pc-sensitive")
                .param("page", "2"));
        assertThat(output.getOut())
                .contains("\"api_key\"=>\"[FILTERED]\"", "\"password_confirmation\"=>\"[FILTERED]\"", "\"page\"=>\"2\"")
                .doesNotContain("k-123-sensitive", "pc-sensitive");
    }
}
