package io.conduit.core.model;

import jakarta.persistence.Column;
import jakarta.persistence.MappedSuperclass;
import java.time.Instant;
import org.springframework.data.annotation.CreatedDate;
import org.springframework.data.annotation.LastModifiedDate;

/**
 * Base class of the four main tables (users, articles, comments, tags): non-null created_at and
 * updated_at, set by JPA auditing in UTC. The auditing listener is registered by the persistence
 * module (META-INF/orm.xml), so the core stays free of Spring Data JPA.
 */
@MappedSuperclass
public abstract class AuditedEntity {

  @CreatedDate
  @Column(name = "created_at", nullable = false, updatable = false)
  private Instant createdAt;

  @LastModifiedDate
  @Column(name = "updated_at", nullable = false)
  private Instant updatedAt;

  public Instant getCreatedAt() {
    return createdAt;
  }

  public Instant getUpdatedAt() {
    return updatedAt;
  }
}
