package main

import (
	"crypto/tls"
	"crypto/x509"
	"errors"
	"net"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"
	"time"
)

func TestLegacyRequiresRemoteProtocolAlert(t *testing.T) {
	// Exercise Go's real TCP error wrapping against a loopback-only TLS server.
	server := httptest.NewUnstartedServer(http.NotFoundHandler())
	server.TLS = &tls.Config{MinVersion: tls.VersionTLS12}
	server.StartTLS()
	defer server.Close()
	for _, version := range []uint16{tls.VersionTLS10, tls.VersionTLS11} {
		if err := checkLegacy(server.Listener.Addr().String(), version); err != nil {
			t.Errorf("%s: %v", tls.VersionName(version), err)
		}
	}

	if checkRejection(nil) == nil {
		t.Fatal("accepted legacy TLS went unnoticed")
	}
	for _, cause := range []error{
		errors.New("no protocols available"),
		&net.DNSError{IsTimeout: true},
		&net.OpError{Op: "local error", Err: tls.AlertError(70)},
		&net.OpError{Op: "remote error", Err: tls.AlertError(40)},
	} {
		if err := checkRejection(cause); err == nil || !strings.Contains(err.Error(), "inconclusive") {
			t.Errorf("%v should be inconclusive, got %v", cause, err)
		}
	}
}

func TestExactRedirect(t *testing.T) {
	want := "https://learn.douglasriches.com/reader.css"
	for _, tc := range []struct {
		status    int
		locations []string
		ok        bool
	}{
		{301, []string{want}, true},
		{200, []string{want}, false},
		{301, nil, false},
		{301, []string{want, want}, false},
		{301, []string{"https://learn.douglasriches.com/"}, false},
		{301, []string{"http://learn.douglasriches.com/reader.css"}, false},
		{301, []string{"https://example.com/reader.css"}, false},
	} {
		resp := &http.Response{StatusCode: tc.status, Header: http.Header{"Location": tc.locations}}
		if err := checkRedirect(resp, "/reader.css"); (err == nil) != tc.ok {
			t.Errorf("status %d and locations %v: got %v", tc.status, tc.locations, err)
		}
	}
}

func TestHTTPSPolicy(t *testing.T) {
	now := time.Now()
	const year = "max-age=31536000"
	leaf := &x509.Certificate{NotAfter: now.Add(15 * 24 * time.Hour)}
	resp := &http.Response{
		StatusCode: 404,
		Header:     http.Header{"Strict-Transport-Security": {year}},
		TLS: &tls.ConnectionState{
			PeerCertificates: []*x509.Certificate{leaf},
			VerifiedChains:   [][]*x509.Certificate{{leaf}},
		},
	}
	if err := checkHTTPS(resp, 404, now); err != nil {
		t.Fatal(err)
	}
	if err := checkHTTPS(resp, 200, now); err == nil {
		t.Fatal("unexpected status passed")
	}
	if err := checkHTTPS(resp, 404, now.Add(24*time.Hour)); err == nil {
		t.Fatal("14-day warning was missed")
	}
	for _, values := range [][]string{nil, {year, year}, {"max-age=60"}, {year + "; includeSubDomains"}, {year + "; preload"}} {
		resp.Header["Strict-Transport-Security"] = values
		if err := checkHTTPS(resp, 404, now); err == nil {
			t.Errorf("unexpected HSTS policy passed: %v", values)
		}
	}
	resp.Header.Set("Strict-Transport-Security", year)
	resp.TLS.VerifiedChains = nil
	if err := checkHTTPS(resp, 404, now); err == nil {
		t.Fatal("unverified certificate passed")
	}
}
