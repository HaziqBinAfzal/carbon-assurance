package main

import (
	"fmt"
	"strings"
	"testing"

	"github.com/hyperledger/fabric-chaincode-go/v2/pkg/cid"
	"github.com/hyperledger/fabric-chaincode-go/v2/shim"
	"google.golang.org/protobuf/types/known/timestamppb"
)

type testIdentity struct {
	cid.ClientIdentity
	id   string
	msp  string
	role string
}

func (i *testIdentity) GetID() (string, error) {
	return i.id, nil
}

func (i *testIdentity) GetMSPID() (string, error) {
	return i.msp, nil
}

func (i *testIdentity) GetAttributeValue(
	name string,
) (string, bool, error) {
	if name == "carbon.role" && i.role != "" {
		return i.role, true, nil
	}
	return "", false, nil
}

type testLedger struct {
	shim.ChaincodeStubInterface
	state map[string][]byte
	tx    int
}

func (l *testLedger) GetState(key string) ([]byte, error) {
	return l.state[key], nil
}

func (l *testLedger) PutState(key string, value []byte) error {
	l.state[key] = append([]byte(nil), value...)
	return nil
}

func (l *testLedger) CreateCompositeKey(
	namespace string,
	attributes []string,
) (string, error) {
	return "\x00" + namespace + "\x00" +
		strings.Join(attributes, "\x00") + "\x00", nil
}

func (l *testLedger) GetTxID() string {
	return fmt.Sprintf("test-tx-%d", l.tx)
}

func (l *testLedger) GetTxTimestamp() (
	*timestamppb.Timestamp, error,
) {
	return &timestamppb.Timestamp{
		Seconds: 1800000000 + int64(l.tx),
	}, nil
}

type testContext struct {
	ledger   *testLedger
	identity *testIdentity
}

func (c *testContext) GetStub() shim.ChaincodeStubInterface {
	return c.ledger
}

func (c *testContext) GetClientIdentity() cid.ClientIdentity {
	return c.identity
}

func (c *testContext) login(id, msp, role string) {
	c.identity = &testIdentity{
		id:   id,
		msp:  msp,
		role: role,
	}
	c.ledger.tx++
}

func newTestContext() *testContext {
	return &testContext{
		ledger: &testLedger{
			state: make(map[string][]byte),
		},
	}
}

func mustSucceed(t *testing.T, err error) {
	t.Helper()
	if err != nil {
		t.Fatalf("unexpected rejection: %v", err)
	}
}

func mustReject(t *testing.T, err error, expected string) {
	t.Helper()
	if err == nil {
		t.Fatalf("expected rejection: %s", expected)
	}
	if !strings.Contains(err.Error(), expected) {
		t.Fatalf("expected %q, received %q", expected, err)
	}
}

func TestCarbonCreditLifecycle(t *testing.T) {
	c := &CarbonContract{}
	ctx := newTestContext()
	hash := strings.Repeat("a", 64)

	ctx.login("operator-a", CorporateMSP, "operator")
	_, err := c.RegisterOperator(ctx)
	mustSucceed(t, err)

	ctx.login("operator-b", CorporateMSP, "operator")
	_, err = c.RegisterOperator(ctx)
	mustSucceed(t, err)

	ctx.login("verifier", VerificationMSP, "verifier")
	mustSucceed(t, c.RegisterStandard(
		ctx, "DEMO-STANDARD", 1000000, hash,
	))

	mustSucceed(t, c.RegisterVerification(
		ctx, "V1", "operator-a", "P1", 2026,
		"S1", "DEMO-STANDARD", hash, 1000000, true,
	))

	ctx.login("registry", VerificationMSP, "registry")

	mustSucceed(t, c.RegisterRegistryRecord(
		ctx, "REG-A", "A1", "P1", 2026,
		"S1", hash, "ELIGIBLE",
	))

	mustSucceed(t, c.RegisterRegistryRecord(
		ctx, "REG-B", "B1", "P1", 2026,
		"S1", hash, "ELIGIBLE",
	))

	t.Run("wrong beneficiary", func(t *testing.T) {
		ctx.login("operator-b", CorporateMSP, "operator")

		mustReject(t, c.IssueCredit(
			ctx, "C1", "V1", "REG-A", "A1",
		), "another beneficiary")
	})

	t.Run("authorized issuance", func(t *testing.T) {
		ctx.login("operator-a", CorporateMSP, "operator")

		mustSucceed(t, c.IssueCredit(
			ctx, "C1", "V1", "REG-A", "A1",
		))

		credit, err := c.ReadCredit(ctx, "C1")
		mustSucceed(t, err)

		if credit.Status != StatusIssued ||
			credit.OwnerID != "operator-a" ||
			credit.QuantityGrams != 1000000 {
			t.Fatalf("incorrect issued credit: %+v", credit)
		}
	})

	t.Run("duplicate across registries", func(t *testing.T) {
		mustReject(t, c.IssueCredit(
			ctx, "C2", "V1", "REG-B", "B1",
		), "already reserved")

		duplicate, err := c.CheckDuplicate(
			ctx, "p1", 2026, "s1",
		)
		mustSucceed(t, err)

		if !duplicate {
			t.Fatal("canonical reservation missing")
		}
	})

	t.Run("unregistered recipient", func(t *testing.T) {
		mustReject(t, c.TransferCredit(
			ctx, "C1", "unknown",
		), "not registered")
	})

	t.Run("unauthorized transfer", func(t *testing.T) {
		ctx.login("operator-b", CorporateMSP, "operator")

		mustReject(t, c.TransferCredit(
			ctx, "C1", "operator-a",
		), "not the credit owner")
	})

	t.Run("authorized transfer", func(t *testing.T) {
		ctx.login("operator-a", CorporateMSP, "operator")

		mustSucceed(t, c.TransferCredit(
			ctx, "C1", "operator-b",
		))

		credit, err := c.ReadCredit(ctx, "C1")
		mustSucceed(t, err)

		if credit.OwnerID != "operator-b" {
			t.Fatal("ownership was not transferred")
		}
	})

	t.Run("retirement", func(t *testing.T) {
		ctx.login("operator-b", CorporateMSP, "operator")

		mustSucceed(t, c.RetireCredit(
			ctx, "C1", "Controlled examination test",
		))

		credit, err := c.ReadCredit(ctx, "C1")
		mustSucceed(t, err)

		if credit.Status != StatusRetired ||
			credit.RetiredAt == "" {
			t.Fatal("retirement not recorded")
		}
	})

	t.Run("transfer after retirement", func(t *testing.T) {
		mustReject(t, c.TransferCredit(
			ctx, "C1", "operator-a",
		), "only active credits")
	})

	t.Run("reissuance after retirement", func(t *testing.T) {
		ctx.login("operator-a", CorporateMSP, "operator")

		mustReject(t, c.IssueCredit(
			ctx, "C3", "V1", "REG-B", "B1",
		), "already reserved")
	})
}

func TestExternalRegistryReservations(t *testing.T) {
	c := &CarbonContract{}
	ctx := newTestContext()
	hash := strings.Repeat("b", 64)

	for _, status := range []string{"ISSUED", "RETIRED"} {
		t.Run(status, func(t *testing.T) {
			ctx.login("registry", VerificationMSP, "registry")

			mustSucceed(t, c.RegisterRegistryRecord(
				ctx, "REG-A", status, "PROJECT", 2026,
				status, hash, status,
			))

			duplicate, err := c.CheckDuplicate(
				ctx, "PROJECT", 2026, status,
			)
			mustSucceed(t, err)

			if !duplicate {
				t.Fatal("external unit was not reserved")
			}

			mustReject(t, c.RegisterRegistryRecord(
				ctx, "REG-B", status, "PROJECT", 2026,
				status, hash, "ELIGIBLE",
			), "already reserved")
		})
	}

	t.Run("invalid status", func(t *testing.T) {
		mustReject(t, c.RegisterRegistryRecord(
			ctx, "REG-A", "INVALID", "PROJECT", 2026,
			"S3", hash, "UNKNOWN",
		), "unsupported registry status")
	})
}

func TestTransactionAuthorization(t *testing.T) {
	c := &CarbonContract{}
	ctx := newTestContext()
	hash := strings.Repeat("c", 64)

	ctx.login("operator", CorporateMSP, "operator")

	t.Run("operator cannot register standards", func(t *testing.T) {
		mustReject(t, c.RegisterStandard(
			ctx, "STANDARD", 1000000, hash,
		), "organization not authorized")
	})

	t.Run("operator cannot register registry records", func(t *testing.T) {
		mustReject(t, c.RegisterRegistryRecord(
			ctx, "REG", "R1", "P1", 2026,
			"S1", hash, "ELIGIBLE",
		), "organization not authorized")
	})

	t.Run("missing certificate role", func(t *testing.T) {
		ctx.login("unknown", CorporateMSP, "")

		_, err := c.RegisterOperator(ctx)
		mustReject(t, err, "required role")
	})

	t.Run("unknown organization", func(t *testing.T) {
		ctx.login("unknown", "UnknownMSP", "operator")

		_, err := c.RegisterOperator(ctx)
		mustReject(t, err, "organization not authorized")
	})
}
