package io.conduit.core.service;

import static io.conduit.core.service.UserValidationTest.FAKE_ENCODER;
import static org.assertj.core.api.Assertions.assertThat;

import io.conduit.core.model.User;
import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.Test;

/** RULE-020: deleting a user removes their comments, then their articles, then the user. */
class AccountDeletionTest {

  @Test
  void deletesCommentsThenArticlesThenTheUser() {
    InMemoryUserRepository users = new InMemoryUserRepository();
    User alice =
        new UserService(users, FAKE_ENCODER)
            .register(new UserRegistration("alice", "alice@example.com", "secret"));
    List<String> calls = new ArrayList<>();
    InMemoryArticleRepository articles = new InMemoryArticleRepository();
    articles.onDeleteAllByAuthor = id -> calls.add("articles of " + id);
    InMemoryCommentRepository comments = new InMemoryCommentRepository();
    comments.onDeleteAllByAuthor = id -> calls.add("comments of " + id);
    long id = alice.getId();

    new AccountDeletionService(users, articles, comments).delete(id);

    assertThat(calls).containsExactly("comments of " + id, "articles of " + id);
    assertThat(users.saved).doesNotContain(alice);
  }

  @Test
  void missingUserIsANoOp() {
    InMemoryUserRepository users = new InMemoryUserRepository();
    List<String> calls = new ArrayList<>();
    InMemoryArticleRepository articles = new InMemoryArticleRepository();
    articles.onDeleteAllByAuthor = id -> calls.add("a");
    InMemoryCommentRepository comments = new InMemoryCommentRepository();
    comments.onDeleteAllByAuthor = id -> calls.add("c");
    new AccountDeletionService(users, articles, comments).delete(42L);
    assertThat(calls).isEmpty();
  }
}
