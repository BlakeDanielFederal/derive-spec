package io.conduit.core.model;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

/** A Conduit user, mapped onto the legacy {@code users} table. */
@Entity
@Table(name = "users")
public class User extends AuditedEntity {

  @Id
  @GeneratedValue(strategy = GenerationType.IDENTITY)
  @Column(name = "id")
  private Long id;

  @Column(name = "username")
  private String username;

  @Column(name = "email")
  private String email;

  /** One-way digest of the password; the plain password is never stored. */
  @Column(name = "password_digest")
  private String passwordDigest;

  @Column(name = "image")
  private String image;

  @Column(name = "bio", columnDefinition = "text")
  private String bio;

  protected User() {}

  public User(String username, String email, String passwordDigest) {
    this.username = username;
    this.email = email;
    this.passwordDigest = passwordDigest;
  }

  public Long getId() {
    return id;
  }

  public String getUsername() {
    return username;
  }

  public String getEmail() {
    return email;
  }

  public String getPasswordDigest() {
    return passwordDigest;
  }

  public String getImage() {
    return image;
  }

  public String getBio() {
    return bio;
  }

  public void setUsername(String username) {
    this.username = username;
  }

  public void setEmail(String email) {
    this.email = email;
  }

  public void setPasswordDigest(String passwordDigest) {
    this.passwordDigest = passwordDigest;
  }

  public void setImage(String image) {
    this.image = image;
  }

  public void setBio(String bio) {
    this.bio = bio;
  }
}
