plugins {
    `java-library`
}

// Persistence adapters: Spring Data JPA repositories, adapters implementing the
// core repository interfaces, Specifications, and the Flyway migrations.
dependencies {
    api(project(":module:core"))
    implementation(libs.spring.boot.starter.data.jpa)
    implementation(libs.flyway.core)
    runtimeOnly(libs.flyway.postgresql)
    runtimeOnly(libs.postgresql)

    testImplementation(libs.spring.boot.starter.test)
    testImplementation(libs.spring.security.crypto)
    // Used when a Docker daemon exists; here the tests run against the local
    // conduit_v2_test database (see src/test/resources/application.yml).
    testImplementation(libs.testcontainers.postgresql)
    testImplementation(libs.testcontainers.junit)
}
