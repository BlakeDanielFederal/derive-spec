package io.conduit.api.error;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import io.conduit.api.ApiWebMvcTest;
import io.conduit.api.controller.AuthenticationController;
import io.conduit.core.error.ValidationException;
import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.annotation.Import;
import org.springframework.http.MediaType;
import org.springframework.security.test.context.support.WithMockUser;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RestController;

/** The @RestControllerAdvice: 422 field map, 404 for unrouted methods, generic 500. */
@ApiWebMvcTest(controllers = AuthenticationController.class)
@Import(ApiExceptionHandlerTest.ThrowingController.class)
@WithMockUser
class ApiExceptionHandlerTest {

  @Autowired MockMvc mvc;

  @RestController
  static class ThrowingController {
    @GetMapping("/probe/invalid")
    void invalid() {
      throw new ValidationException(
          Map.of("title", List.of("can't be blank"), "body", List.of("can't be blank", "x")));
    }

    @GetMapping("/probe/boom")
    void boom() {
      throw new IllegalStateException("unexpected");
    }

    @PostMapping("/probe/echo")
    Map<String, Object> echo(@RequestBody Map<String, Object> body) {
      return body;
    }
  }

  @Test
  void validationException_is422WithTheFieldMap() throws Exception {
    mvc.perform(get("/probe/invalid"))
        .andExpect(status().isUnprocessableEntity())
        .andExpect(jsonPath("$.title[0]").value("can't be blank"))
        .andExpect(jsonPath("$.body.length()").value(2));
  }

  @Test
  void unexpectedException_isAGeneric500() throws Exception {
    mvc.perform(get("/probe/boom"))
        .andExpect(status().isInternalServerError())
        .andExpect(jsonPath("$.status").value(500))
        .andExpect(jsonPath("$.error").value("Internal Server Error"));
  }

  @Test
  void unsupportedMethodOnAKnownRoute_is404() throws Exception {
    mvc.perform(post("/probe/boom")).andExpect(status().isNotFound());
  }

  @Test
  void unreadableBody_is400() throws Exception {
    mvc.perform(post("/probe/echo").contentType(MediaType.APPLICATION_JSON).content("{nope"))
        .andExpect(status().isBadRequest());
  }
}
