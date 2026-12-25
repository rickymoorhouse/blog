// Private quick capture and access to the existing utils service behind Tailscale Serve.
package main

import (
	"bytes"
	"context"
	_ "embed"
	"encoding/json"
	"io"
	"log"
	"net/http"
	"net/http/httputil"
	"net/url"
	"os"
	"os/exec"
	"path/filepath"
	"regexp"
	"time"
)

//go:embed index.html
var page []byte

//go:embed apple-touch-icon.png
var icon []byte

//go:embed composer.js
var composer []byte

//go:embed desk.js
var js []byte

//go:embed desk.css
var css []byte

var idPattern = regexp.MustCompile("^[0-9a-f]{32}$")

func gateway(owner, host string, utils http.Handler, quick http.Handler) http.Handler {
	mux := http.NewServeMux()
	mux.Handle("/quick/", quick)
	mux.Handle("/", utils)
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		w.Header().Set("X-Frame-Options", "DENY")
		w.Header().Set("Cache-Control", "no-store")
		if owner == "" || r.Header.Get("Tailscale-User-Login") != owner || r.Host != host {
			http.Error(w, "Private service", 403)
			return
		}
		if r.Method != "GET" && r.Method != "HEAD" && r.Header.Get("Origin") != "https://"+host {
			http.Error(w, "Invalid origin", 403)
			return
		}
		for _, h := range []string{"Tailscale-User-Login", "Tailscale-User-Name", "Tailscale-User-Profile-Pic"} {
			r.Header.Del(h)
		}
		mux.ServeHTTP(w, r)
	})
}

func main() {
	dir := os.Getenv("QUICK_HOME")
	if !filepath.IsAbs(dir) {
		log.Fatal("Set QUICK_HOME")
	}
	run := func(ctx context.Context, action string, input []byte) ([]byte, error) {
		script := "worker.py"
		if action == "overview" || action == "cards" || action == "edit" {
			script = "desk.py"
		}
		path := filepath.Join(dir, script)
		if action == "inventory" {
			path = filepath.Join(dir, "site", "scripts", "book_dashboard.py")
			if _, err := os.Stat(path); os.IsNotExist(err) {
				path = filepath.Join(dir, "site", ".preview", "book-tools", "book_dashboard.py")
			}
		}
		cmd := exec.CommandContext(ctx, filepath.Join(dir, "venv/bin/python"), path, action)
		cmd.Dir = filepath.Join(dir, "site")
		cmd.Stdin = bytes.NewReader(input)
		return cmd.Output()
	}
	go func() {
		for {
			ctx, cancel := context.WithTimeout(context.Background(), 4*time.Minute)
			if _, err := run(ctx, "drain", nil); err != nil {
				log.Print("queue check failed: ", err)
			}
			cancel()
			time.Sleep(30 * time.Second)
		}
	}()
	q := http.NewServeMux()
	q.HandleFunc("GET /quick/composer.js", func(w http.ResponseWriter, r *http.Request) {
		w.Header().Set("Content-Type", "text/javascript; charset=utf-8")
		w.Write(composer)
	})
	q.HandleFunc("POST /quick/media", func(w http.ResponseWriter, r *http.Request) {
		if r.Header.Get("Content-Type") != "image/jpeg" {
			http.Error(w, "Expected JPEG", 415)
			return
		}
		data, err := io.ReadAll(http.MaxBytesReader(w, r.Body, 4<<20))
		if err != nil {
			http.Error(w, "Photo too large", 413)
			return
		}
		ctx, cancel := context.WithTimeout(r.Context(), 25*time.Second)
		defer cancel()
		out, err := run(ctx, "upload", data)
		if err != nil {
			http.Error(w, "Could not process this photo", 400)
			return
		}
		w.Header().Set("Content-Type", "application/json")
		w.Write(out)
	})
	q.HandleFunc("GET /quick/media/{id}", func(w http.ResponseWriter, r *http.Request) {
		id := r.PathValue("id")
		if !idPattern.MatchString(id) {
			http.NotFound(w, r)
			return
		}
		w.Header().Set("Content-Type", "image/jpeg")
		http.ServeFile(w, r, filepath.Join(dir, "media", id+".jpg"))
	})
	q.HandleFunc("GET /quick/desk.js", func(w http.ResponseWriter, r *http.Request) {
		w.Header().Set("Content-Type", "text/javascript; charset=utf-8")
		w.Write(js)
	})
	q.HandleFunc("GET /quick/desk.css", func(w http.ResponseWriter, r *http.Request) {
		w.Header().Set("Content-Type", "text/css; charset=utf-8")
		w.Write(css)
	})
	q.HandleFunc("GET /quick/apple-touch-icon.png", func(w http.ResponseWriter, r *http.Request) {
		w.Header().Set("Content-Type", "image/png")
		w.Write(icon)
	})
	q.HandleFunc("GET /quick/{$}", func(w http.ResponseWriter, r *http.Request) {
		w.Header().Set("Content-Type", "text/html; charset=utf-8")
		w.Header().Set("Content-Security-Policy", "default-src 'none'; script-src 'self' 'unsafe-inline'; style-src 'self'; connect-src 'self'; img-src 'self' data:; frame-ancestors 'none'; base-uri 'none'")
		w.Write(page)
	})
	for route, action := range map[string]string{"GET /quick/books": "inventory", "GET /quick/overview": "overview", "GET /quick/cards": "cards", "POST /quick/cards": "edit"} {
		action := action
		q.HandleFunc(route, func(w http.ResponseWriter, r *http.Request) {
			var input []byte
			if action == "edit" {
				var err error
				input, err = io.ReadAll(http.MaxBytesReader(w, r.Body, 100000))
				if err != nil || !json.Valid(input) || r.Header.Get("Content-Type") != "application/json" {
					http.Error(w, "Invalid card", 400)
					return
				}
			}
			timeout := 25 * time.Second
			if action == "inventory" {
				timeout = 2 * time.Minute
			}
			ctx, cancel := context.WithTimeout(r.Context(), timeout)
			defer cancel()
			out, err := run(ctx, action, input)
			if err != nil {
				log.Printf("%s failed: %v", action, err)
				http.Error(w, "Dashboard unavailable", 503)
				return
			}
			w.Header().Set("Content-Type", "application/json")
			w.Write(out)
		})
	}
	q.HandleFunc("POST /quick/post", func(w http.ResponseWriter, r *http.Request) {
		if r.Header.Get("Content-Type") != "application/json" {
			http.Error(w, "Expected JSON", 415)
			return
		}
		b, err := io.ReadAll(http.MaxBytesReader(w, r.Body, 32768))
		if err != nil || !json.Valid(b) {
			http.Error(w, "Invalid or oversized note", 400)
			return
		}
		ctx, cancel := context.WithTimeout(r.Context(), 20*time.Second)
		defer cancel()
		out, err := run(ctx, "submit", b)
		if err != nil {
			http.Error(w, "Unable to queue. Your text is still here.", 503)
			return
		}
		w.Header().Set("Content-Type", "application/json")
		w.Write(out)
	})
	q.HandleFunc("GET /quick/status/{id}", func(w http.ResponseWriter, r *http.Request) {
		id := r.PathValue("id")
		if !idPattern.MatchString(id) {
			http.NotFound(w, r)
			return
		}
		b, err := os.ReadFile(filepath.Join(dir, "queue", id+".json"))
		var result struct {
			Status string
			Done   bool
		}
		if err != nil || json.Unmarshal(b, &result) != nil {
			http.NotFound(w, r)
			return
		}
		w.Header().Set("Content-Type", "application/json")
		json.NewEncoder(w).Encode(result)
	})
	target, _ := url.Parse("http://127.0.0.1:18999")
	proxy := httputil.NewSingleHostReverseProxy(target)
	server := http.Server{Addr: "127.0.0.1:18998", ReadHeaderTimeout: 10 * time.Second, IdleTimeout: 60 * time.Second,
		Handler: gateway(os.Getenv("QUICK_OWNER"), os.Getenv("QUICK_HOST"), proxy, q)}
	log.Fatal(server.ListenAndServe())
}
