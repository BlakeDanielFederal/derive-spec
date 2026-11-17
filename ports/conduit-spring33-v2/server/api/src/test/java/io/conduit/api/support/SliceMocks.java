package io.conduit.api.support;

import io.conduit.core.service.ArticleService;
import io.conduit.core.service.CommentService;
import io.conduit.core.service.ProfileService;
import io.conduit.core.service.TagService;
import io.conduit.core.service.UserService;
import org.springframework.boot.test.mock.mockito.MockBean;

/**
 * Base class of the {@link ApiSliceTest} tests: a mock of every domain service the controllers use,
 * so each slice loads all controllers. Tests autowire the mocks they stub.
 */
public abstract class SliceMocks {

  @MockBean protected UserService userServiceMock;
  @MockBean protected TagService tagServiceMock;
  @MockBean protected ProfileService profileServiceMock;
  @MockBean protected ArticleService articleServiceMock;
  @MockBean protected CommentService commentServiceMock;
}
