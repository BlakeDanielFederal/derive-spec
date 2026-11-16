package io.conduit.article;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import io.conduit.common.StrongParams;

import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Optional;

/**
 * Legacy {@code params.require(:article).permit(:title, :description, :body, tagList: [])} in
 * ArticlesController, with Rails' JSON params wrapper (a body without {@code article} is wrapped
 * from its top-level Article column names; {@code tagList} is not a column, so it is never
 * wrapped).
 *
 * <ul>
 *   <li>The permitted hash is in the filter's order (title, description, body, tagList), not the
 *       request's: that is the order legacy assigns, and so the order an update writes.</li>
 *   <li>A scalar key whose value is an array or object is dropped; {@code tagList} is kept only
 *       when it is an array of scalars (nulls removed, values cast to strings).</li>
 * </ul>
 */
public final class ArticleParams {

    /** Legacy articles column names (the params wrapper's attribute list). */
    private static final List<String> COLUMNS =
            List.of("id", "title", "slug", "description", "body", "user_id", "created_at", "updated_at");
    private static final List<String> PERMITTED = List.of("title", "description", "body");

    private final Map<String, String> attributes;
    private final List<String> tagList;

    private ArticleParams(Map<String, String> attributes, List<String> tagList) {
        this.attributes = attributes;
        this.tagList = tagList;
    }

    public static ArticleParams require(JsonNode body) {
        ObjectNode article = StrongParams.require(body, "article", COLUMNS);
        Map<String, String> attributes = new LinkedHashMap<>();
        for (String key : PERMITTED) {
            if (article.has(key) && StrongParams.isScalar(article.get(key))) {
                attributes.put(key, StrongParams.cast(article.get(key)));
            }
        }
        Optional<List<String>> tags = StrongParams.arrayOfScalars(article.get("tagList"));
        return new ArticleParams(attributes, tags.orElse(null));
    }

    /** Whether {@code tagList} was permitted ({@code article_params[:tagList]} is not nil). */
    public boolean hasTagList() {
        return tagList != null;
    }

    /** {@code article_params[:tagList]}, or null when it was not permitted. */
    public List<String> tagList() {
        return tagList;
    }

    /**
     * Assigns title, description and body ({@code article_params.except(:tagList)}) and returns
     * the attribute names written, in write order.
     */
    public List<String> applyTo(Article article) {
        attributes.forEach((key, value) -> {
            switch (key) {
                case "title" -> article.setTitle(value);
                case "description" -> article.setDescription(value);
                case "body" -> article.setBody(value);
                default -> throw new IllegalStateException(key);
            }
        });
        return new ArrayList<>(attributes.keySet());
    }
}
