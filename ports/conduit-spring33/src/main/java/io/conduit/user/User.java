package io.conduit.user;

import io.conduit.common.TimestampedEntity;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.JoinTable;
import jakarta.persistence.ManyToMany;
import jakarta.persistence.Table;
import jakarta.persistence.Transient;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;

import java.util.LinkedHashSet;
import java.util.Set;

/** Legacy {@code users} table (db/schema.rb:62-72). */
@Entity
@Table(name = "users")
public class User extends TimestampedEntity {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @NotBlank(message = "can't be blank")
    private String username;

    @NotBlank(message = "can't be blank")
    private String email;

    @Column(name = "password_digest")
    private String passwordDigest;

    private String image;

    @Column(columnDefinition = "text")
    private String bio;

    /** Users this user follows, stored in the legacy {@code followers} table. */
    @ManyToMany(fetch = FetchType.LAZY)
    @JoinTable(name = "followers",
            joinColumns = @JoinColumn(name = "follower_id"),
            inverseJoinColumns = @JoinColumn(name = "following_id"))
    private Set<User> following = new LinkedHashSet<>();

    /** Plain-text password; never persisted (legacy has_secure_password virtual attribute). */
    @Transient
    @NotBlank(message = "can't be blank")
    @Size(max = 72, message = "is too long (maximum is 72 characters)")
    private String password;

    /** Set when a new password was assigned and its digest is still to be computed. */
    @Transient
    private boolean passwordAssigned;

    /** Optional confirmation; checked only when supplied (legacy has_secure_password). */
    @Transient
    private String passwordConfirmation;

    public User() {
    }

    public User(String username, String email, String password) {
        this.username = username;
        this.email = email;
        setPassword(password);
    }

    public Long getId() { return id; }
    public String getUsername() { return username; }
    public void setUsername(String username) { this.username = username; }
    public String getEmail() { return email; }
    public void setEmail(String email) { this.email = email; }
    public String getPasswordDigest() { return passwordDigest; }
    public void setPasswordDigest(String passwordDigest) { this.passwordDigest = passwordDigest; }
    public String getImage() { return image; }
    public void setImage(String image) { this.image = image; }
    public String getBio() { return bio; }
    public void setBio(String bio) { this.bio = bio; }
    public Set<User> getFollowing() { return following; }
    public String getPassword() { return password; }
    /** Assigns a new plaintext password (legacy {@code password=}); its digest is computed on save. */
    public void setPassword(String password) {
        this.password = password;
        this.passwordAssigned = password != null && !password.isEmpty();
    }

    boolean isPasswordAssigned() { return passwordAssigned; }

    void markPasswordDigested() { this.passwordAssigned = false; }
    public String getPasswordConfirmation() { return passwordConfirmation; }
    public void setPasswordConfirmation(String passwordConfirmation) { this.passwordConfirmation = passwordConfirmation; }
}
