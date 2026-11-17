package io.conduit.user;

import com.fasterxml.jackson.databind.JsonNode;
import io.conduit.auth.CurrentUser;
import io.conduit.auth.SkipAuthorization;
import io.conduit.common.RecordInvalidException;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;
import org.springframework.web.servlet.support.ServletUriComponentsBuilder;

import java.util.LinkedHashMap;
import java.util.Map;

/** Legacy UsersController (app/controllers/users_controller.rb), RULE-008, RULE-029, RULE-056. */
@RestController
public class UsersController {

    private final UserService users;

    public UsersController(UserService users) {
        this.users = users;
    }

    /** POST /api/users (users#create; skips authorization). 201 {"user":{...}} or 422 {"errors":{...}}. */
    @SkipAuthorization
    @PostMapping("/api/users")
    public ResponseEntity<Object> create(@RequestBody(required = false) JsonNode body) {
        UserParams params = UserParams.require(body);
        User user = new User();
        params.applyTo(user);
        try {
            User saved = users.create(user);
            return ResponseEntity.status(HttpStatus.CREATED)
                    .location(ServletUriComponentsBuilder.fromCurrentContextPath()
                            .path("/api/users/{id}").buildAndExpand(saved.getId()).toUri())
                    .body(UserJson.rooted(saved));
        } catch (RecordInvalidException invalid) {
            Map<String, Object> errors = new LinkedHashMap<>();
            errors.put("errors", invalid.getErrors().asMap());
            return ResponseEntity.unprocessableEntity().body(errors);
        }
    }

    /** GET /api/user (users#current). */
    @GetMapping("/api/user")
    public Map<String, Object> current(@CurrentUser User currentUser) {
        return UserJson.rooted(currentUser);
    }

    /**
     * PUT /api/user (users#custom_update): updates the authenticated user only (design D3); any
     * id in the body is ignored. The password is required on every update and may be changed
     * without the current one (legacy, RULE-029 open question kept). 422 carries the bare errors.
     */
    @PutMapping("/api/user")
    public ResponseEntity<Object> update(@CurrentUser User currentUser, @RequestBody(required = false) JsonNode body) {
        UserParams params = UserParams.require(body);
        params.applyTo(currentUser);
        try {
            return ResponseEntity.ok(UserJson.rooted(users.update(currentUser)));
        } catch (RecordInvalidException invalid) {
            return ResponseEntity.unprocessableEntity().body(invalid.getErrors().asMap());
        }
    }

    /**
     * GET /api/users/:id is routed (resources :users, only: [:show, :create]) but UsersController
     * has no show action: legacy answers 404 (AbstractController::ActionNotFound) before any
     * before_action runs, with or without a token.
     */
    @SkipAuthorization
    @GetMapping("/api/users/{id}")
    public Object show(@PathVariable String id) {
        throw new ResponseStatusException(HttpStatus.NOT_FOUND, "The action 'show' could not be found for UsersController");
    }
}
