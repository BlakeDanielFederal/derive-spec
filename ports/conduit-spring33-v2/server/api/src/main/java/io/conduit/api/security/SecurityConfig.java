package io.conduit.api.security;

import io.conduit.api.config.ConduitProperties;
import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.util.matcher.NegatedRequestMatcher;
import org.springframework.security.web.util.matcher.OrRequestMatcher;
import org.springframework.security.web.util.matcher.RequestMatcher;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.CorsConfigurationSource;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;
import org.springframework.web.servlet.handler.HandlerMappingIntrospector;

/**
 * The single security filter chain: stateless, no CSRF, form login or HTTP basic, CORS from
 * configuration. A JWT resource server (HS256) authenticates bearer tokens. Deny by default: the
 * public endpoints are open, requests no controller handles fall through to Spring MVC (404), and
 * every other request must be authenticated, else the legacy 401 {@code {"errors":"Unauthorized"}}.
 */
@Configuration(proxyBeanMethods = false)
public class SecurityConfig {

  @Bean
  SecurityFilterChain securityFilterChain(
      HttpSecurity http,
      LegacyAuthenticationEntryPoint entryPoint,
      LegacyBearerTokenResolver tokenResolver,
      JwtDecoder jwtDecoder,
      UserJwtAuthenticationConverter authenticationConverter,
      HandlerMappingIntrospector introspector)
      throws Exception {
    RequestMatcher unrouted = new NegatedRequestMatcher(new RoutedRequestMatcher(introspector));
    return http.csrf(AbstractHttpConfigurer::disable)
        .formLogin(AbstractHttpConfigurer::disable)
        .httpBasic(AbstractHttpConfigurer::disable)
        .logout(AbstractHttpConfigurer::disable)
        .requestCache(AbstractHttpConfigurer::disable)
        .sessionManagement(s -> s.sessionCreationPolicy(SessionCreationPolicy.STATELESS))
        .cors(Customizer.withDefaults())
        .exceptionHandling(e -> e.authenticationEntryPoint(entryPoint))
        .oauth2ResourceServer(
            o ->
                o.bearerTokenResolver(tokenResolver)
                    .authenticationEntryPoint(entryPoint)
                    .jwt(
                        jwt ->
                            jwt.decoder(jwtDecoder)
                                .jwtAuthenticationConverter(authenticationConverter)))
        .authorizeHttpRequests(
            auth ->
                auth.requestMatchers("/error")
                    .permitAll()
                    .requestMatchers(PublicEndpoints.MATCHER)
                    .permitAll()
                    .requestMatchers(unrouted)
                    .permitAll()
                    .anyRequest()
                    .authenticated())
        .build();
  }

  @Bean
  LegacyBearerTokenResolver legacyBearerTokenResolver(HandlerMappingIntrospector introspector) {
    return new LegacyBearerTokenResolver(
        new OrRequestMatcher(
            PublicEndpoints.MATCHER,
            new NegatedRequestMatcher(new RoutedRequestMatcher(introspector))));
  }

  @Bean
  CorsConfigurationSource corsConfigurationSource(ConduitProperties properties) {
    UrlBasedCorsConfigurationSource source = new UrlBasedCorsConfigurationSource();
    List<String> origins = properties.cors().allowedOrigins();
    if (!origins.isEmpty()) {
      CorsConfiguration cors = new CorsConfiguration();
      cors.setAllowedOrigins(origins);
      cors.setAllowedMethods(List.of("GET", "POST", "PUT", "DELETE", "OPTIONS"));
      cors.setAllowedHeaders(List.of("Authorization", "Content-Type"));
      source.registerCorsConfiguration("/api/**", cors);
    }
    return source;
  }
}
