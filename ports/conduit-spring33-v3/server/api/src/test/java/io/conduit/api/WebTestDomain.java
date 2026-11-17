package io.conduit.api;

import io.conduit.api.response.ArticleAssembler;
import io.conduit.core.repository.UserRepository;
import io.conduit.core.service.ArticleService;
import io.conduit.core.service.CommentService;
import io.conduit.core.service.ProfileService;
import io.conduit.core.service.TagService;
import io.conduit.core.testing.InMemoryArticleRepository;
import io.conduit.core.testing.InMemoryCommentRepository;
import io.conduit.core.testing.InMemoryFollowRepository;
import io.conduit.core.testing.InMemoryTagRepository;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;

/**
 * The article, comment, tag and profile services of the web slices: the real domain services over
 * in-memory repositories (users come from {@link WebTestUsers}), plus the article assembler.
 */
@TestConfiguration(proxyBeanMethods = false)
@Import(ArticleAssembler.class)
public class WebTestDomain {

  @Bean
  InMemoryFollowRepository followRepository() {
    return new InMemoryFollowRepository();
  }

  @Bean
  InMemoryArticleRepository articleRepository(InMemoryFollowRepository follows) {
    return new InMemoryArticleRepository().withFollows(follows);
  }

  @Bean
  InMemoryTagRepository tagRepository() {
    return new InMemoryTagRepository();
  }

  @Bean
  ArticleService articleService(InMemoryArticleRepository articles, InMemoryTagRepository tags) {
    return new ArticleService(articles, tags);
  }

  @Bean
  InMemoryCommentRepository commentRepository() {
    return new InMemoryCommentRepository();
  }

  @Bean
  CommentService commentService(
      InMemoryArticleRepository articles,
      InMemoryCommentRepository comments,
      InMemoryFollowRepository follows) {
    return new CommentService(articles, comments, follows);
  }

  @Bean
  ProfileService profileService(UserRepository users, InMemoryFollowRepository follows) {
    return new ProfileService(users, follows);
  }

  @Bean
  TagService tagService(InMemoryTagRepository tags) {
    return new TagService(tags);
  }
}
