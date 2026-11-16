package io.conduit.tag;

import io.conduit.auth.SkipAuthorization;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

import java.util.Map;

/**
 * Legacy TagsController (skips authorization for the whole controller, RULE-054):
 * GET /api/tags answers {@code {"tags": Tag.pluck(:name)}}, in id order.
 */
@RestController
@SkipAuthorization
public class TagsController {

    private final TagRepository tags;

    public TagsController(TagRepository tags) {
        this.tags = tags;
    }

    @GetMapping("/api/tags")
    public Map<String, Object> index() {
        return Map.of("tags", tags.findAll(org.springframework.data.domain.Sort.by("id")).stream().map(Tag::getName).toList());
    }
}
