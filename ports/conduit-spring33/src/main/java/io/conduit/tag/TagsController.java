package io.conduit.tag;

import io.conduit.auth.SkipAuthorization;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

import java.util.Map;

/**
 * Legacy TagsController (skips authorization for the whole controller, RULE-054):
 * GET /api/tags answers {@code {"tags": Tag.pluck(:name)}} (RULE-069). Legacy SQLite reads
 * {@code SELECT name FROM tags} from the unique index on name, so the names come in byte order
 * (BINARY collation), which {@link TagRepository#allNames()} reproduces.
 *
 * <p>The top-level {@code resources :tags} (RULE-065) serves the same index at GET /tags. Its
 * other routes (show, create, update, destroy) name actions this controller lacks: legacy answers
 * AbstractController::ActionNotFound (404), which unmapped paths give here as well.
 */
@RestController
@SkipAuthorization
public class TagsController {

    private final TagRepository tags;

    public TagsController(TagRepository tags) {
        this.tags = tags;
    }

    @GetMapping({"/api/tags", "/api/tags.{format:[^.]+}", "/tags", "/tags.{format:[^.]+}"})
    public Map<String, Object> index() {
        return Map.of("tags", tags.allNames());
    }
}
