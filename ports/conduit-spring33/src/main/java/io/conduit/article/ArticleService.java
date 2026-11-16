package io.conduit.article;

import io.conduit.common.RecordInvalidException;
import io.conduit.common.RecordValidator;
import io.conduit.common.ValidationErrors;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

/**
 * Saves articles with the legacy Article model's validations (app/models/article.rb). A failed
 * validation throws {@link RecordInvalidException} and nothing is written.
 */
@Service
public class ArticleService {

    private final ArticleRepository articles;
    private final RecordValidator validator;

    public ArticleService(ArticleRepository articles, RecordValidator validator) {
        this.articles = articles;
        this.validator = validator;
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
        return articles.saveAndFlush(article);
    }
}
