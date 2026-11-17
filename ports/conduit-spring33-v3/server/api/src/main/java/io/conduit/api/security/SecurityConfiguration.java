package io.conduit.api.security;

import io.conduit.api.config.ConduitProperties;
import io.conduit.core.service.UserService;
import java.util.List;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.CorsConfigurationSource;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;
import org.springframework.web.servlet.mvc.method.annotation.RequestMappingHandlerMapping;

/**
 * The single security filter chain: stateless, no CSRF / form login / HTTP basic, CORS from
 * configuration, deny by default.
 *
 * <p>Requests authenticate with an HS256 bearer token through the OAuth2 resource server
 * (RULE-004): {@link LegacyBearerTokenResolver} reads the legacy header forms, {@link
 * TokenUserConverter} loads the token's user as the principal, and {@link
 * LegacyAuthenticationEntryPoint} writes the legacy 401 (or 404 for an unknown route). The routes
 * legacy leaves open are {@link PublicEndpoints}.
 */
@Configuration(proxyBeanMethods = false)
@EnableConfigurationProperties(ConduitProperties.class)
public class SecurityConfiguration {

  @Bean
  SecurityFilterChain securityFilterChain(
      HttpSecurity http,
      LegacyAuthenticationEntryPoint entryPoint,
      JwtDecoder jwtDecoder,
      UserService users)
      throws Exception {
    http.csrf(AbstractHttpConfigurer::disable)
        .formLogin(AbstractHttpConfigurer::disable)
        .httpBasic(AbstractHttpConfigurer::disable)
        .logout(AbstractHttpConfigurer::disable)
        .requestCache(AbstractHttpConfigurer::disable)
        .sessionManagement(s -> s.sessionCreationPolicy(SessionCreationPolicy.STATELESS))
        .cors(cors -> {})
        .authorizeHttpRequests(
            auth ->
                auth.requestMatchers("/error")
                    .permitAll()
                    .requestMatchers(PublicEndpoints.matcher())
                    .permitAll()
                    .anyRequest()
                    .authenticated())
        .oauth2ResourceServer(
            oauth2 ->
                oauth2
                    .bearerTokenResolver(new LegacyBearerTokenResolver(PublicEndpoints.matcher()))
                    .authenticationEntryPoint(entryPoint)
                    .jwt(
                        jwt ->
                            jwt.decoder(jwtDecoder)
                                .jwtAuthenticationConverter(new TokenUserConverter(users))))
        .exceptionHandling(e -> e.authenticationEntryPoint(entryPoint));
    return http.build();
  }

  @Bean
  RouteLookup routeLookup(
      @Qualifier("requestMappingHandlerMapping") RequestMappingHandlerMapping mapping) {
    return new RouteLookup(mapping);
  }

  @Bean
  LegacyAuthenticationEntryPoint legacyAuthenticationEntryPoint(RouteLookup routes) {
    return new LegacyAuthenticationEntryPoint(routes);
  }

  @Bean
  CorsConfigurationSource corsConfigurationSource(ConduitProperties properties) {
    UrlBasedCorsConfigurationSource source = new UrlBasedCorsConfigurationSource();
    List<String> origins = properties.cors().allowedOrigins();
    if (!origins.isEmpty()) {
      CorsConfiguration config = new CorsConfiguration();
      config.setAllowedOrigins(origins);
      config.setAllowedMethods(List.of("GET", "POST", "PUT", "DELETE", "OPTIONS"));
      config.setAllowedHeaders(List.of("Authorization", "Content-Type"));
      source.registerCorsConfiguration("/**", config);
    }
    return source;
  }
}
