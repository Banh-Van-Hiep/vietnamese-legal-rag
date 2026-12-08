package com.legalai.backend.auth;

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.security.SecureRandom;
import java.time.Duration;
import java.time.Instant;
import java.time.temporal.ChronoUnit;
import java.util.Base64;
import java.util.HexFormat;
import java.util.Locale;
import java.util.Optional;
import java.util.concurrent.TimeUnit;
import java.util.regex.Pattern;
import com.legalai.backend.common.exception.ApiException;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Profile;
import org.springframework.dao.DuplicateKeyException;
import org.springframework.security.crypto.bcrypt.BCryptPasswordEncoder;
import org.springframework.stereotype.Service;

/** Email + password accounts with opaque server-side session tokens (ADR 0006). */
@Service
@Profile("rag")
public class AuthService {
    public record Session(AuthUser user, String token, Duration ttl) { }
    private static final Pattern EMAIL = Pattern.compile("[^\\s@]+@[^\\s@]+\\.[^\\s@]+");
    private static final Pattern TOKEN = Pattern.compile("[A-Za-z0-9_-]{43}");
    private final AuthStore store;
    private final BCryptPasswordEncoder encoder = new BCryptPasswordEncoder();
    private final SecureRandom random = new SecureRandom();
    private final Duration ttl;
    private final RateLimiter loginFailures;
    /** Compared against when the email is unknown, so both paths cost one BCrypt check. */
    private final String dummyHash;

    public AuthService(AuthStore store, @Value("${app.auth.session-days:7}") int sessionDays,
            @Value("${app.auth.login-failures:10}") int loginFailures,
            @Value("${app.auth.login-failure-window-minutes:15}") int windowMinutes) {
        if (sessionDays < 1 || sessionDays > 90) { throw new IllegalArgumentException("Invalid session lifetime"); }
        this.store = store;
        this.ttl = Duration.ofDays(sessionDays);
        this.loginFailures = new RateLimiter(loginFailures, TimeUnit.MINUTES.toNanos(windowMinutes), System::nanoTime);
        this.dummyHash = encoder.encode("not-a-real-password");
    }

    public Session register(String rawEmail, String password) {
        String email = email(rawEmail);
        if (!validPassword(password)) {
            throw new ApiException(400, "INVALID_REQUEST", "Mật khẩu phải dài 8–64 ký tự.", false);
        }
        Instant now = now();
        long id;
        try { id = store.createUser(email, encoder.encode(password), now); }
        catch (DuplicateKeyException taken) {
            throw new ApiException(409, "EMAIL_TAKEN", "Email này đã được đăng ký.", false);
        }
        return open(new AuthUser(id, email), now);
    }

    public Session login(String rawEmail, String password) {
        String email = rawEmail == null ? "" : rawEmail.strip().toLowerCase(Locale.ROOT);
        if (loginFailures.blocked(email)) { throw RateLimiter.limited(); }
        var account = store.account(email);
        // BCrypt only reads 72 bytes; a longer input can never be a valid password here (see validPassword).
        String candidate = password != null && password.getBytes(StandardCharsets.UTF_8).length <= 72 ? password : "";
        boolean ok = encoder.matches(candidate, account.map(AuthStore.Account::passwordHash).orElse(dummyHash))
                && account.isPresent() && !candidate.isEmpty();
        if (!ok) {
            loginFailures.record(email);
            throw new ApiException(401, "INVALID_CREDENTIALS", "Email hoặc mật khẩu không đúng.", false);
        }
        loginFailures.clear(email);
        Instant now = now();
        store.deleteExpiredSessions(now);
        return open(new AuthUser(account.get().id(), account.get().email()), now);
    }

    public Optional<AuthUser> resolve(String token) {
        if (token == null || !TOKEN.matcher(token).matches()) { return Optional.empty(); }
        return store.session(hash(token), now());
    }

    public void logout(String token) {
        if (token != null && TOKEN.matcher(token).matches()) { store.deleteSession(hash(token)); }
    }

    private Session open(AuthUser user, Instant now) {
        byte[] bytes = new byte[32];
        random.nextBytes(bytes);
        String token = Base64.getUrlEncoder().withoutPadding().encodeToString(bytes);
        store.createSession(hash(token), user.id(), now, now.plus(ttl));
        return new Session(user, token, ttl);
    }

    static String email(String raw) {
        String email = raw == null ? "" : raw.strip().toLowerCase(Locale.ROOT);
        if (email.length() > 254 || !EMAIL.matcher(email).matches()) {
            throw new ApiException(400, "INVALID_REQUEST", "Email không hợp lệ.", false);
        }
        return email;
    }

    /** 8–64 code points; BCrypt reads at most 72 bytes, so longer UTF-8 input is refused, not truncated. */
    static boolean validPassword(String password) {
        if (password == null) { return false; }
        int length = password.codePointCount(0, password.length());
        return length >= 8 && length <= 64 && password.getBytes(StandardCharsets.UTF_8).length <= 72;
    }

    private static Instant now() { return Instant.now().truncatedTo(ChronoUnit.MICROS); }

    private static String hash(String token) {
        try { return HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(token.getBytes(StandardCharsets.US_ASCII))); }
        catch (NoSuchAlgorithmException e) { throw new IllegalStateException(e); }
    }
}
