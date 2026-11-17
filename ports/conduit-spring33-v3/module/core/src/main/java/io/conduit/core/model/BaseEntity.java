package io.conduit.core.model;

import jakarta.persistence.Column;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.MappedSuperclass;
import java.time.Instant;
import org.springframework.data.annotation.CreatedDate;
import org.springframework.data.annotation.LastModifiedDate;

/**
 * The common base of every model (RULE-044): a database-generated id and the created/updated
 * timestamps, set by JPA auditing in UTC. It has no table of its own.
 */
@MappedSuperclass
public abstract class BaseEntity {

  @Id
  @GeneratedValue(strategy = GenerationType.IDENTITY)
  @Column(name = "id")
  private Long id;

  @CreatedDate
  @Column(name = "created_at", nullable = false, updatable = false)
  private Instant createdAt;

  @LastModifiedDate
  @Column(name = "updated_at", nullable = false)
  private Instant updatedAt;

  public Long getId() {
    return id;
  }

  public Instant getCreatedAt() {
    return createdAt;
  }

  public Instant getUpdatedAt() {
    return updatedAt;
  }

  /** Entities are equal when they are the same persisted row (same type family and id). */
  @Override
  public final boolean equals(Object other) {
    if (this == other) {
      return true;
    }
    if (!(other instanceof BaseEntity that) || id == null || that.getId() == null) {
      return false;
    }
    boolean related =
        getClass().isAssignableFrom(that.getClass())
            || that.getClass().isAssignableFrom(getClass());
    return related && id.equals(that.getId());
  }

  @Override
  public final int hashCode() {
    return id == null ? System.identityHashCode(this) : id.hashCode();
  }
}
