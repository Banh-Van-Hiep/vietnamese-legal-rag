package com.legalai.backend.auth;

import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Profile;
import org.springframework.web.cors.CorsUtils;
import org.springframework.web.servlet.HandlerInterceptor;
import org.springframework.web.servlet.config.annotation.InterceptorRegistry;
import org.springframework.web.servlet.config.annotation.WebMvcConfigurer;

/** Every public API except account endpoints and health requires a valid session (ADR 0006). */
@Configuration
@Profile("rag")
public class AuthInterceptor implements WebMvcConfigurer, HandlerInterceptor {
    private final AuthService auth;

    public AuthInterceptor(AuthService auth) { this.auth = auth; }

    @Override
    public void addInterceptors(InterceptorRegistry registry) {
        registry.addInterceptor(this).addPathPatterns("/api/v1/**").excludePathPatterns("/api/v1/auth/**", "/api/v1/health");
    }

    @Override
    public boolean preHandle(HttpServletRequest request, HttpServletResponse response, Object handler) {
        if (CorsUtils.isPreFlightRequest(request)) { return true; }
        request.setAttribute(AuthUser.ATTRIBUTE,
                auth.resolve(AuthController.token(request)).orElseThrow(AuthUser::unauthenticated));
        return true;
    }
}
