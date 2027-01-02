package main

// CreditStatus represents the current lifecycle state.
type CreditStatus string

const (
	StatusIssued  CreditStatus = "ISSUED"
	StatusRetired CreditStatus = "RETIRED"
)

// MitigationUnit identifies the underlying environmental benefit.
// Registry-specific identifiers alone cannot prevent double counting.
type MitigationUnit struct {
	ProjectID  string `json:"project_id"`
	Vintage    int    `json:"vintage"`
	UnitSerial string `json:"unit_serial"`
}

// Verification records an authorized verification decision.
// Evidence is stored off-chain; its SHA-256 digest is recorded here.
type Verification struct {
	BeneficiaryID string         `json:"beneficiary_id"`
	ID            string         `json:"id"`
	Unit          MitigationUnit `json:"unit"`
	Standard      string         `json:"standard"`
	EvidenceHash  string         `json:"evidence_hash"`
	QuantityGrams int64          `json:"quantity_grams"`
	Approved      bool           `json:"approved"`
	VerifierID    string         `json:"verifier_id"`
	VerifierMSP   string         `json:"verifier_msp"`
	VerifiedAt    string         `json:"verified_at"`
	TransactionID string         `json:"transaction_id"`
}

// CarbonCredit represents a verified carbon credit ledger asset.
type CarbonCredit struct {
	ID               string         `json:"id"`
	Unit             MitigationUnit `json:"unit"`
	Registry         string         `json:"registry"`
	RegistryCreditID string         `json:"registry_credit_id"`
	VerificationID   string         `json:"verification_id"`
	EvidenceHash     string         `json:"evidence_hash"`
	Standard         string         `json:"standard"`
	QuantityGrams    int64          `json:"quantity_grams"`
	OwnerID          string         `json:"owner_id"`
	OwnerMSP         string         `json:"owner_msp"`
	Status           CreditStatus   `json:"status"`
	IssuedAt         string         `json:"issued_at"`
	UpdatedAt        string         `json:"updated_at"`
	RetiredAt        string         `json:"retired_at"`
	RetirementReason string         `json:"retirement_reason"`
	TransactionID    string         `json:"transaction_id"`
}

// RegistryRecord associates a registry entry with a canonical unit.
type RegistryRecord struct {
	Status           string         `json:"status"`
	Registry         string         `json:"registry"`
	RegistryCreditID string         `json:"registry_credit_id"`
	Unit             MitigationUnit `json:"unit"`
	EvidenceHash     string         `json:"evidence_hash"`
	RegisteredBy     string         `json:"registered_by"`
	RegisteredAt     string         `json:"registered_at"`
	TransactionID    string         `json:"transaction_id"`
}

// CreditHistory represents a historical ledger state.
type CreditHistory struct {
	TransactionID string        `json:"transaction_id"`
	Timestamp     string        `json:"timestamp"`
	Deleted       bool          `json:"deleted"`
	Credit        *CarbonCredit `json:"credit,omitempty"`
}
