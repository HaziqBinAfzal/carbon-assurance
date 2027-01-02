package main

import (
	"os"
	"path/filepath"
	"testing"
)

func TestSingleFile(t *testing.T) {
	dir := t.TempDir()
	if _, err := singleFile(dir); err == nil {
		t.Fatal("accepted empty directory")
	}
	if err := os.WriteFile(filepath.Join(dir, "identity.pem"), []byte("identity"), 0600); err != nil {
		t.Fatal(err)
	}
	got, err := singleFile(dir)
	if err != nil || string(got) != "identity" {
		t.Fatalf("unexpected result %q %v", got, err)
	}
	if err := os.WriteFile(filepath.Join(dir, "second.pem"), []byte("second"), 0600); err != nil {
		t.Fatal(err)
	}
	if _, err := singleFile(dir); err == nil {
		t.Fatal("accepted multiple identity files")
	}
}
