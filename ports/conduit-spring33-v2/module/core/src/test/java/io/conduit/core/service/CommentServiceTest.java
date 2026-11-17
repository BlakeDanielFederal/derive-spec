package io.conduit.core.service;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import io.conduit.core.error.NotFoundException;
import io.conduit.core.error.ValidationException;
import io.conduit.core.model.User;
import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

/**
 * Comment rules over fakes: RULE-024 create, RULE-015 body required on create, RULE-046 listing,
 * RULE-023 delete among own comments, RULE-003 following flag.
 */
class CommentServiceTest {

  InMemoryCommentRepository comments;
  InMemoryFollowRepository follows;
  CommentService service;
  User alice;
  User bob;

  @BeforeEach
  void setUp() {
    InMemoryUserRepository users = new InMemoryUserRepository();
    InMemoryArticleRepository articles = new InMemoryArticleRepository();
    comments = new InMemoryCommentRepository();
    follows = new InMemoryFollowRepository();
    service = new CommentService(articles, comments, follows);
    alice = users.save(new User("alice", "alice@example.com", "d"));
    bob = users.save(new User("bob", "bob@example.com", "d"));
    ArticleService articleService = new ArticleService(articles, new InMemoryTagRepository());
    articleService.create(alice, new ArticleDraft("One", "d", "b", List.of()));
    articleService.create(alice, new ArticleDraft("Two", "d", "b", List.of()));
  }

  // RULE-024 Successful creation: attributed to the current user, on the slug's article
  @Test
  void createAttributesTheCommentToTheCurrentUser() {
    CommentDetails d = service.create("one", bob, "nice");
    assertThat(d.comment().getBody()).isEqualTo("nice");
    assertThat(d.author()).isSameAs(bob);
    assertThat(d.comment().getArticle().getSlug()).isEqualTo("one");
    assertThat(comments.saved).hasSize(1);
  }

  // RULE-024 Unknown article
  @Test
  void unknownArticleIsNotFound() {
    assertThatThrownBy(() -> service.create("nope", bob, "x"))
        .isInstanceOf(NotFoundException.class);
    assertThatThrownBy(() -> service.list("nope")).isInstanceOf(NotFoundException.class);
    assertThatThrownBy(() -> service.delete("nope", bob, 1L)).isInstanceOf(NotFoundException.class);
  }

  // RULE-024 Validation failure / RULE-015 Blank body on creation
  @Test
  void blankBodyIsRejectedAndNothingIsStored() {
    for (String body : new String[] {null, "", "   "}) {
      assertThatThrownBy(() -> service.create("one", bob, body))
          .isInstanceOf(ValidationException.class)
          .satisfies(
              e ->
                  assertThat(((ValidationException) e).getErrors())
                      .isEqualTo(Map.of("body", List.of("can't be blank"))));
    }
    assertThat(comments.saved).isEmpty();
  }

  // RULE-046 Listing comments: every comment in the system, whatever the slug
  @Test
  void listingReturnsEveryComment() {
    service.create("one", bob, "on one");
    service.create("two", alice, "on two");
    List<CommentDetails> list = service.list("one");
    assertThat(list).extracting(d -> d.comment().getBody()).containsExactly("on one", "on two");
    assertThat(list).allSatisfy(d -> assertThat(d.following()).isFalse());
  }

  // RULE-023 Deleting own comment (through any article slug)
  @Test
  void deletingOwnComment() {
    Long id = service.create("one", bob, "mine").comment().getId();
    service.delete("two", bob, id);
    assertThat(comments.saved).isEmpty();
  }

  // RULE-023 Deleting another user's comment: not found, comment kept
  @Test
  void deletingAnotherUsersCommentIsNotFound() {
    Long id = service.create("one", bob, "bob's").comment().getId();
    assertThatThrownBy(() -> service.delete("one", alice, id))
        .isInstanceOf(NotFoundException.class);
    assertThatThrownBy(() -> service.delete("one", alice, 999L))
        .isInstanceOf(NotFoundException.class);
    assertThat(comments.saved).hasSize(1);
  }

  // RULE-003 Following flag computed: whether the comment's author follows the viewer
  @Test
  void followingSaysWhetherTheAuthorFollowsTheViewer() {
    assertThat(service.create("one", bob, "first").following()).isFalse();
    follows.add(bob.getId(), alice.getId());
    assertThat(service.create("one", bob, "second").following()).isFalse();
    follows.add(bob.getId(), bob.getId());
    assertThat(service.create("one", bob, "third").following()).isTrue();
  }
}
