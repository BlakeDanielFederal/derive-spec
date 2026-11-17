package io.conduit.core.service;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import io.conduit.core.error.NotFoundException;
import io.conduit.core.error.ValidationException;
import io.conduit.core.model.Article;
import io.conduit.core.model.Comment;
import io.conduit.core.model.Follow;
import io.conduit.core.model.User;
import io.conduit.core.testing.InMemoryArticleRepository;
import io.conduit.core.testing.InMemoryCommentRepository;
import io.conduit.core.testing.InMemoryFollowRepository;
import io.conduit.core.testing.InMemoryTagRepository;
import io.conduit.core.testing.InMemoryUserRepository;
import io.conduit.core.testing.PlainTextPasswordEncoder;
import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;

/**
 * derive-article-comments at the domain service: create (RULE-007, RULE-036), the article
 * precondition (RULE-008), delete (RULE-028), the unscoped list (RULE-035) and the following flag
 * (RULE-045).
 */
class CommentServiceTest {

  private final InMemoryArticleRepository articleRows = new InMemoryArticleRepository();
  private final InMemoryCommentRepository commentRows = new InMemoryCommentRepository();
  private final InMemoryFollowRepository follows = new InMemoryFollowRepository();
  private final ArticleService articles =
      new ArticleService(articleRows, new InMemoryTagRepository());
  private final CommentService service = new CommentService(articleRows, commentRows, follows);
  private final UserService users =
      new UserService(new InMemoryUserRepository(), new PlainTextPasswordEncoder());
  private final User author = user("cauthor");
  private final User reader = user("creader");
  private final Article first = article("First");
  private final Article second = article("Second");

  private User user(String name) {
    return users.register(new NewUser(name, name + "@example.com", "pw"));
  }

  private Article article(String title) {
    return articles.create(author, new ArticleDraft(title, "d", "b", List.of()));
  }

  // RULE-007

  @Test
  void validComment_isSavedAndReturned() {
    CommentDetails created = service.create(reader, "first", "hello");

    assertThat(created.comment().getId()).isNotNull();
    assertThat(created.comment().getBody()).isEqualTo("hello");
    assertThat(commentRows.all()).containsExactly(created.comment());
  }

  @Test
  void blankBody_isAValidationErrorAndNothingIsSaved() {
    for (String blank : new String[] {null, "", "   "}) {
      assertThatThrownBy(() -> service.create(reader, "first", blank))
          .isInstanceOfSatisfying(
              ValidationException.class,
              e -> assertThat(e.errors()).isEqualTo(Map.of("body", List.of("can't be blank"))));
    }
    assertThat(commentRows.all()).isEmpty();
  }

  // RULE-036

  @Test
  void createdComment_isOnTheSluggedArticle_writtenByTheCurrentUser() {
    Comment comment = service.create(reader, "second", "hello").comment();

    assertThat(comment.getArticle()).isEqualTo(second);
    assertThat(comment.getArticleId()).isEqualTo(second.getId());
    assertThat(comment.getAuthor()).isEqualTo(reader);
  }

  // RULE-008

  @Test
  void unknownSlug_isNotFound_forEveryActionAndDoesNothing() {
    Comment existing = service.create(reader, "first", "keep").comment();

    assertThatThrownBy(() -> service.list("nope")).isInstanceOf(NotFoundException.class);
    assertThatThrownBy(() -> service.create(reader, "nope", "x"))
        .isInstanceOf(NotFoundException.class);
    assertThatThrownBy(() -> service.create(reader, "nope", ""))
        .isInstanceOf(NotFoundException.class);
    assertThatThrownBy(() -> service.delete(reader, "nope", existing.getId()))
        .isInstanceOf(NotFoundException.class);
    assertThat(commentRows.all()).containsExactly(existing);
  }

  @Test
  void knownSlug_letsTheActionProceed() {
    service.create(reader, "first", "a");

    assertThat(service.list("first")).hasSize(1);
  }

  // RULE-028

  @Test
  void authorDeletesOwnComment_itIsGone() {
    Comment comment = service.create(reader, "first", "bye").comment();

    service.delete(reader, "first", comment.getId());

    assertThat(commentRows.all()).isEmpty();
  }

  @Test
  void ownCommentDeletedThroughAnotherArticlesSlug_isGone() {
    Comment comment = service.create(reader, "first", "bye").comment();

    service.delete(reader, "second", comment.getId());

    assertThat(commentRows.all()).isEmpty();
  }

  @Test
  void anotherUsersComment_orAnUnknownId_isNotFoundAndStays() {
    Comment comment = service.create(reader, "first", "mine").comment();

    assertThatThrownBy(() -> service.delete(author, "first", comment.getId()))
        .isInstanceOf(NotFoundException.class);
    assertThatThrownBy(() -> service.delete(reader, "first", 9999L))
        .isInstanceOf(NotFoundException.class);
    assertThatThrownBy(() -> service.delete(reader, "first", null))
        .isInstanceOf(NotFoundException.class);
    assertThat(commentRows.all()).containsExactly(comment);
  }

  // RULE-035

  @Test
  void list_holdsEveryComment_onAnyArticle_inIdOrder() {
    Comment onFirst = service.create(reader, "first", "on first").comment();
    Comment onSecond = service.create(author, "second", "on second").comment();

    assertThat(service.list("second"))
        .extracting(CommentDetails::comment)
        .containsExactly(onFirst, onSecond);
  }

  @Test
  void listedComments_areDescribedWithoutAViewer_soFollowingIsFalse() {
    follows.save(new Follow(reader.getId(), reader.getId()));
    service.create(reader, "first", "x");

    assertThat(service.list("first")).extracting(CommentDetails::following).containsExactly(false);
  }

  // RULE-045

  @Test
  void followingIsTrue_whenTheCommentAuthorFollowsTheViewer() {
    Comment comment = service.create(reader, "first", "x").comment();
    follows.save(new Follow(reader.getId(), author.getId()));

    assertThat(service.describe(comment, author).following()).isTrue();
    assertThat(service.describe(comment, user("stranger")).following()).isFalse();
  }

  @Test
  void followingDirection_isAuthorFollowsViewer_notTheReverse() {
    Comment comment = service.create(reader, "first", "x").comment();
    follows.save(new Follow(author.getId(), reader.getId()));

    assertThat(service.describe(comment, author).following()).isFalse();
  }

  @Test
  void followingIsFalse_withNoViewer() {
    Comment comment = service.create(reader, "first", "x").comment();

    assertThat(service.describe(comment, null).following()).isFalse();
  }

  @Test
  void createdComment_isDescribedForItsAuthor() {
    follows.save(new Follow(reader.getId(), reader.getId()));

    assertThat(service.create(reader, "first", "self").following()).isTrue();
    assertThat(service.create(author, "first", "plain").following()).isFalse();
  }
}
