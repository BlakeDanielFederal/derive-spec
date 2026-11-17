package io.conduit.comment;

import io.conduit.article.Article;
import io.conduit.article.ArticleRepository;
import io.conduit.user.User;
import io.conduit.user.UserRepository;

final class CommentFixture {

    final User author;
    final Article article;

    CommentFixture(UserRepository users, ArticleRepository articles) {
        author = users.saveAndFlush(new User("author", "author@example.com", null));
        article = articles.saveAndFlush(new Article(author, "T", "D", "B"));
    }
}
