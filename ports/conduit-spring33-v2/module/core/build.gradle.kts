plugins {
    `java-library`
}

// Domain core: entities, domain services, repository interfaces, domain errors.
// Depends on Jakarta APIs only, plus Spring Data's persistence-agnostic auditing
// annotations (@CreatedDate/@LastModifiedDate). No Spring Web, no Security.
dependencies {
    api(libs.jakarta.persistence.api)
    api(libs.jakarta.transaction.api)
    implementation(libs.spring.data.commons)
}
