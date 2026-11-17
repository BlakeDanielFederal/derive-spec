package io.conduit.api.config;

import io.conduit.core.repository.ArticleRepository;
import io.conduit.core.repository.CommentRepository;
import io.conduit.core.repository.FollowRepository;
import io.conduit.core.repository.TagRepository;
import io.conduit.core.repository.UserRepository;
import io.conduit.core.service.AccountDeletionService;
import io.conduit.core.service.ArticleService;
import io.conduit.core.service.CommentService;
import io.conduit.core.service.PasswordEncoder;
import io.conduit.core.service.ProfileService;
import io.conduit.core.service.TagService;
import io.conduit.core.service.UserService;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

/** Domain services of module:core, which carries no Spring annotations, wired as beans. */
@Configuration(proxyBeanMethods = false)
public class DomainConfig {

  @Bean
  UserService userService(UserRepository users, PasswordEncoder passwordEncoder) {
    return new UserService(users, passwordEncoder);
  }

  @Bean
  AccountDeletionService accountDeletionService(
      UserRepository users, ArticleRepository articles, CommentRepository comments) {
    return new AccountDeletionService(users, articles, comments);
  }

  @Bean
  TagService tagService(TagRepository tags) {
    return new TagService(tags);
  }

  @Bean
  ProfileService profileService(UserRepository users, FollowRepository follows) {
    return new ProfileService(users, follows);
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
}
