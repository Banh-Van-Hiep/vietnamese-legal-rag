package com.legalai.backend.auth;

import com.legalai.backend.common.exception.ApiException;
import jakarta.servlet.http.HttpServletRequest;

/** Signed-in account resolved from the session cookie by {@link AuthInterceptor}. */
public record AuthUser(long id, String email) {
    static final String ATTRIBUTE = AuthUser.class.getName();

    /** The account of a request that passed {@link AuthInterceptor}; never trusts client-sent IDs. */
    public static AuthUser of(HttpServletRequest request) {
        if (request.getAttribute(ATTRIBUTE) instanceof AuthUser user) { return user; }
        throw unauthenticated();
    }

    static ApiException unauthenticated() {
        return new ApiException(401, "UNAUTHENTICATED", "Bạn cần đăng nhập để tiếp tục.", false);
    }
}
