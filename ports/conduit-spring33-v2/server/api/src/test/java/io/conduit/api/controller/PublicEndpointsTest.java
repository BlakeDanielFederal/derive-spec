package io.conduit.api.controller;

import static org.mockito.BDDMockito.given;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import io.conduit.api.support.ApiSliceTest;
import io.conduit.api.support.SliceMocks;
import io.conduit.core.service.TagService;
import io.conduit.core.service.UserService;
import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.test.web.servlet.MockMvc;

/** RULE-049: the tag list needs no credentials and returns every tag name. */
@ApiSliceTest
class PublicEndpointsTest extends SliceMocks {

  @Autowired MockMvc mvc;
  @Autowired TagService tagService;
  @Autowired UserService userService;

  @Test
  void tagsWithoutCredentialsReturnAllNames() throws Exception {
    given(tagService.allNames()).willReturn(List.of("dragons", "training"));
    mvc.perform(get("/api/tags"))
        .andExpect(status().isOk())
        .andExpect(content().json("{\"tags\":[\"dragons\",\"training\"]}", true));
  }

  @Test
  void tagsIgnoreAnInvalidToken() throws Exception {
    given(tagService.allNames()).willReturn(List.of());
    mvc.perform(get("/api/tags").header("Authorization", "Bearer not.a.jwt"))
        .andExpect(status().isOk())
        .andExpect(content().json("{\"tags\":[]}", true));
  }
}
