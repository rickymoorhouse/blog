package main

import (
	"net/http"
	"net/http/httptest"
	"testing"
)

func TestPrivateRoute(t *testing.T) {
	handler := http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if r.Header.Get("Tailscale-User-Login") != "" {
			t.Fatal("forwarded identity")
		}
		w.WriteHeader(204)
	})
	h := gateway("owner", "aerie:8443", handler, handler)
	for _, tc := range []struct {
		user, host, method, origin, path string
		want                             int
	}{
		{"", "aerie:8443", "GET", "", "/", 403},
		{"other", "aerie:8443", "GET", "", "/quick/", 403},
		{"owner", "wrong", "GET", "", "/", 403},
		{"owner", "aerie:8443", "GET", "", "/quick/", 204},
		{"owner", "aerie:8443", "POST", "https://other", "/blog/post", 403},
		{"owner", "aerie:8443", "POST", "https://aerie:8443", "/quick/post", 204},
	} {
		r := httptest.NewRequest(tc.method, "https://"+tc.host+tc.path, nil)
		r.Header.Set("Tailscale-User-Login", tc.user)
		r.Header.Set("Origin", tc.origin)
		w := httptest.NewRecorder()
		h.ServeHTTP(w, r)
		if w.Code != tc.want {
			t.Errorf("%+v got %d", tc, w.Code)
		}
	}
}
