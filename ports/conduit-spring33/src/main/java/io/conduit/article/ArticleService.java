package io.conduit.article;

import io.conduit.common.RecordInvalidException;
import io.conduit.common.RecordValidator;
import io.conduit.common.ValidationErrors;
import io.conduit.tag.Tag;
import io.conduit.tag.TagRepository;
import io.conduit.user.User;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.util.List;
import java.util.Optional;

/**
 * Saves articles with the legacy Article model's validations (app/models/article.rb). A failed
 * validation throws {@link RecordInvalidException} and nothing is written.
 */
@Service
public class ArticleService {

    private final ArticleRepository articles;
    private final RecordValidator validator;
    private final TagRepository tags;

    public ArticleService(ArticleRepository articles, RecordValidator validator, TagRepository tags) {
        this.articles = articles;
        this.validator = validator;
        this.tags = tags;
    }

    /** Legacy {@code Article.find_by_slug} (RULE-013): empty when no article matches. */
    @Transactional(readOnly = true)
    public Optional<Article> findBySlug(String slug) {
        return articles.findFirstBySlugOrderByIdAsc(slug);
    }

    /**
     * Legacy {@code Article#sync_tags} (RULE-030): for each name, {@code Tag.find_or_create_by(name:)}
     * and append it to the article's tags. Nothing is removed and nothing is de-duplicated: a
     * name given twice is attached twice (design open question, kept).
     */
    @Transactional
    public void syncTags(Long articleId, List<String> tagList) {
        for (String name : tagList) {
            Tag tag = tags.findByName(name).orElseGet(() -> tags.saveAndFlush(new Tag(name)));
            articles.insertTagLink(articleId, tag.getId());
        }
    }

    /**
     * Legacy {@code @article.destroy}: a hard delete (RULE-023, RULE-043). The articles_tags and
     * articles_users rows go with it (HABTM); comments are not touched, so an article that still
     * has comments trips the comments foreign key and the delete fails (legacy 500).
     */
    @Transactional
    public void destroy(Article article) {
        articles.delete(articles.findById(article.getId()).orElseThrow());
        articles.flush();
    }

    /**
     * Legacy {@code Article#favorite} (RULE-031): {@code users << user unless users.include? user}.
     * The check and the insert are separate statements, as in legacy (no unique index).
     */
    @Transactional
    public void favorite(Article article, User user) {
        if (!articles.isFavoritedBy(article.getId(), user.getId())) {
            articles.insertFavorite(article.getId(), user.getId());
        }
    }

    /** Legacy {@code Article#unfavorite} (RULE-032): {@code users.delete user}, a no-op for a non-member. */
    @Transactional
    public void unfavorite(Article article, User user) {
        articles.deleteFavorite(article.getId(), user.getId());
    }

    /** Legacy Article#save on a new record. */
    @Transactional
    public Article create(Article article) {
        ValidationErrors errors = new ValidationErrors();
        validator.validateProperties(errors, article, "title", "description", "body");
        // validates :title, uniqueness: true, on: :create (case-sensitive; no index backs it)
        if (articles.existsByTitle(article.getTitle())) {
            errors.add("title", ValidationErrors.TAKEN);
        }
        requireAuthor(errors, article);
        return save(article, errors);
    }

    /** Legacy Article#save on a persisted record: presence is re-checked, title uniqueness is not. */
    @Transactional
    public Article update(Article article) {
        ValidationErrors errors = new ValidationErrors();
        validator.validateProperties(errors, article, "title", "description", "body");
        requireAuthor(errors, article);
        return save(article, errors);
    }

    /** belongs_to :user (required by default under load_defaults 7.0). */
    private static void requireAuthor(ValidationErrors errors, Article article) {
        if (article.getUser() == null) {
            errors.add("user", ValidationErrors.MUST_EXIST);
        }
    }

    private Article save(Article article, ValidationErrors errors) {
        if (!errors.isEmpty()) {
            throw new RecordInvalidException(errors);
        }
        // before_save :generate_slug (RULE-001): recomputed from the title on every save
        article.setSlug(Parameterize.of(article.getTitle()));
        return articles.saveAndFlush(article);
    }
}
