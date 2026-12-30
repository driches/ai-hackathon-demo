// Check the public guide independently of deployments, without credentials.
package main

import (
	"crypto/tls"
	"errors"
	"fmt"
	"net"
	"net/http"
	"os"
	"time"
)

const (
	host          = "learn.douglasriches.com"
	timeout       = 10 * time.Second
	renewalWindow = 14 * 24 * time.Hour
	hsts          = "max-age=31536000"
)

var pages = []struct {
	path   string
	status int
}{
	{"/", http.StatusOK},
	{"/ai-agents-document-tools-tutorial/", http.StatusOK},
	{"/reader.css", http.StatusOK},
	{"/retrieval/", http.StatusNotFound}, // Retired chapter URL.
}

// Only an explicit protocol_version alert from the peer confirms rejection.
// On TCP, Go wraps a private TLS alert type in a net.OpError.
func checkRejection(err error) error {
	if err == nil {
		return errors.New("legacy handshake succeeded, check the Cloudflare minimum TLS version")
	}
	var op *net.OpError
	if errors.As(err, &op) && op.Op == "remote error" && op.Err.Error() == tls.AlertError(70).Error() {
		return nil
	}
	return fmt.Errorf("inconclusive, expected a remote protocol version alert: %w", err)
}

func checkLegacy(address string, version uint16) error {
	// No HTTP data is sent. Limit this one handshake to the version under test.
	conn, err := tls.DialWithDialer(&net.Dialer{Timeout: timeout}, "tcp", address,
		&tls.Config{MinVersion: version, MaxVersion: version})
	if err == nil {
		conn.Close()
	}
	return checkRejection(err)
}

func checkRedirect(resp *http.Response, path string) error {
	want := "https://" + host + path
	loc := resp.Header.Values("Location")
	if resp.StatusCode != http.StatusMovedPermanently || len(loc) != 1 || loc[0] != want {
		return fmt.Errorf("expected a 301 redirect directly to %s", want)
	}
	return nil
}

func checkHTTPS(resp *http.Response, want int, now time.Time) error {
	if resp.StatusCode != want {
		return fmt.Errorf("HTTP %d, expected %d", resp.StatusCode, want)
	}
	fields := resp.Header.Values("Strict-Transport-Security")
	if len(fields) != 1 || fields[0] != hsts {
		return fmt.Errorf("expected a single host-only Strict-Transport-Security header with %s", hsts)
	}
	if resp.TLS == nil || len(resp.TLS.VerifiedChains) == 0 || len(resp.TLS.PeerCertificates) == 0 {
		return errors.New("no verified TLS certificate")
	}
	if expiry := resp.TLS.PeerCertificates[0].NotAfter; !expiry.After(now.Add(renewalWindow)) {
		return fmt.Errorf("certificate expires within 14 days (%s)", expiry.UTC())
	}
	return nil
}

func checkPage(client *http.Client, scheme, path string, status int) error {
	resp, err := client.Get(scheme + "://" + host + path)
	if err != nil {
		return err
	}
	defer resp.Body.Close()
	if scheme == "http" {
		return checkRedirect(resp, path)
	}
	return checkHTTPS(resp, status, time.Now())
}

func main() {
	failed := false
	report := func(label string, err error) {
		if err == nil {
			fmt.Printf("PASS %s\n", label)
			return
		}
		fmt.Fprintf(os.Stderr, "FAIL %s: %v\n", label, err)
		failed = true
	}
	for _, version := range []uint16{tls.VersionTLS10, tls.VersionTLS11} {
		report(tls.VersionName(version)+" rejection", checkLegacy(host+":443", version))
	}

	client := &http.Client{
		Timeout:       timeout,
		CheckRedirect: func(*http.Request, []*http.Request) error { return http.ErrUseLastResponse },
	}
	for _, page := range pages {
		report("HTTP redirect "+page.path, checkPage(client, "http", page.path, page.status))
	}
	for _, version := range []uint16{tls.VersionTLS12, tls.VersionTLS13} {
		client.Transport = &http.Transport{
			TLSClientConfig: &tls.Config{MinVersion: version, MaxVersion: version},
		}
		for _, page := range pages {
			report(tls.VersionName(version)+" "+page.path, checkPage(client, "https", page.path, page.status))
		}
		client.CloseIdleConnections()
	}
	if failed {
		os.Exit(1)
	}
}
