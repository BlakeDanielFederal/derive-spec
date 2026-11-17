package io.conduit.core.model;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Table;

/**
 * A registered user (table {@code users}). Only the password digest is stored (RULE-029); image and
 * bio are optional (RULE-014).
 */
@Entity
@Table(name = "users")
public class User extends BaseEntity {

  @Column(name = "username")
  private String username;

  @Column(name = "email")
  private String email;

  @Column(name = "password_digest")
  private String passwordDigest;

  @Column(name = "image")
  private String image;

  @Column(name = "bio")
  private String bio;

  protected User() {}

  public User(String username, String email, String passwordDigest) {
    this.username = username;
    this.email = email;
    this.passwordDigest = passwordDigest;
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

  @Override
  public String toString() {
    return "User[id=" + getId() + ", username=" + username + "]";
  }
}
