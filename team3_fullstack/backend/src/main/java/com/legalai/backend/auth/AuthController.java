package com.legalai.backend.auth;

import java.util.Map;
import java.util.Set;
import com.legalai.backend.common.exception.ApiException;
import com.legalai.backend.common.web.RequestParser;
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Profile;
import org.springframework.http.HttpHeaders;
import org.springframework.http.ResponseCookie;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;
import tools.jackson.databind.JsonNode;

/** Public account API. Responses never echo passwords or tokens; the token travels only in the cookie. */
@RestController
@Profile("rag")
@RequestMapping("/api/v1/auth")
public class AuthController {
    public static final String COOKIE = "legal_session";
    public record Account(String email) { }
    private final AuthService auth;
    private final RequestParser parser;
    private final String secureMode;

    public AuthController(AuthService auth, RequestParser parser, @Value("${app.auth.cookie-secure:auto}") String secureMode) {
        if (!Set.of("auto", "true", "false").contains(secureMode)) { throw new IllegalArgumentException("app.auth.cookie-secure must be auto, true or false"); }
        this.auth = auth; this.parser = parser; this.secureMode = secureMode;
    }

    @PostMapping(value = "/register", consumes = "application/json")
    public ResponseEntity<Account> register(@RequestBody byte[] body, HttpServletRequest request) {
        noQuery(request);
        var node = parser.object(body, Set.of("email", "password"));
        var session = auth.register(string(node, "email"), string(node, "password"));
        return withCookie(ResponseEntity.status(201), session, request);
    }

    @PostMapping(value = "/login", consumes = "application/json")
    public ResponseEntity<Account> login(@RequestBody byte[] body, HttpServletRequest request) {
        noQuery(request);
        var node = parser.object(body, Set.of("email", "password"));
        var session = auth.login(string(node, "email"), string(node, "password"));
        return withCookie(ResponseEntity.ok(), session, request);
    }

    @PostMapping("/logout")
    public ResponseEntity<Void> logout(HttpServletRequest request) {
        noQuery(request);
        auth.logout(token(request));
        return ResponseEntity.noContent().header(HttpHeaders.SET_COOKIE, cookie("", 0, request).toString()).build();
    }

    @GetMapping("/me")
    public Account me(@RequestParam Map<String, String> parameters, HttpServletRequest request) {
        if (!parameters.isEmpty()) { throw ApiException.invalid(); }
        return new Account(auth.resolve(token(request)).orElseThrow(AuthUser::unauthenticated).email());
    }

    static String token(HttpServletRequest request) {
        if (request.getCookies() == null) { return null; }
        for (var cookie : request.getCookies()) {
            if (COOKIE.equals(cookie.getName())) { return cookie.getValue(); }
        }
        return null;
    }

    private ResponseEntity<Account> withCookie(ResponseEntity.BodyBuilder builder, AuthService.Session session, HttpServletRequest request) {
        return builder.header(HttpHeaders.SET_COOKIE, cookie(session.token(), session.ttl().toSeconds(), request).toString())
                .header(HttpHeaders.CACHE_CONTROL, "no-store").body(new Account(session.user().email()));
    }

    /** HttpOnly + SameSite=Strict; Secure when served over HTTPS (directly or behind a proxy that says so). */
    private ResponseCookie cookie(String value, long maxAgeSeconds, HttpServletRequest request) {
        boolean secure = switch (secureMode) {
            case "true" -> true;
            case "false" -> false;
            default -> request.isSecure() || "https".equalsIgnoreCase(request.getHeader("X-Forwarded-Proto"));
        };
        return ResponseCookie.from(COOKIE, value).httpOnly(true).secure(secure).sameSite("Strict").path("/api/")
                .maxAge(maxAgeSeconds).build();
    }

    /** Passwords are taken as typed (no trimming); emails are normalized by AuthService. */
    private static String string(JsonNode node, String key) {
        JsonNode value = node.get(key);
        if (value == null || !value.isString() || value.asString().length() > 512) { throw ApiException.invalid(); }
        return value.asString();
    }

    private static void noQuery(HttpServletRequest request) {
        if (!request.getParameterMap().isEmpty()) { throw ApiException.invalid(); }
    }
}
