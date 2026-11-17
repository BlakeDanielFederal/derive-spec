package io.conduit.api.config;

import io.conduit.core.repository.ArticleRepository;
import io.conduit.core.repository.CommentRepository;
import io.conduit.core.repository.FollowRepository;
import io.conduit.core.repository.TagRepository;
import io.conduit.core.repository.UserRepository;
import io.conduit.core.service.ArticleService;
import io.conduit.core.service.CommentService;
import io.conduit.core.service.PasswordEncoder;
import io.conduit.core.service.ProfileService;
import io.conduit.core.service.TagService;
import io.conduit.core.service.UserService;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

/**
 * Registers the framework-free domain services as beans. Their {@code @Transactional}
 * (jakarta.transaction) methods are honored by Spring's transaction proxies.
 */
@Configuration(proxyBeanMethods = false)
public class DomainServicesConfiguration {

  @Bean
  UserService userService(UserRepository users, PasswordEncoder passwordEncoder) {
    return new UserService(users, passwordEncoder);
  }

  @Bean
  ArticleService articleService(ArticleRepository articles, TagRepository tags) {
    return new ArticleService(articles, tags);
  }

  @Bean
  CommentService commentService(
      ArticleRepository articles, CommentRepository comments, FollowRepository follows) {
    return new CommentService(articles, comments, follows);
  }

  @Bean
  ProfileService profileService(UserRepository users, FollowRepository follows) {
    return new ProfileService(users, follows);
  }

  @Bean
  TagService tagService(TagRepository tags) {
    return new TagService(tags);
  }
}
