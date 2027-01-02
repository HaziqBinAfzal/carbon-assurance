package main

import (
	"testing"

	"github.com/hyperledger/fabric-contract-api-go/v2/contractapi"
)

func TestContractInitialization(t *testing.T) {
	chaincode, err := contractapi.NewChaincode(&CarbonContract{})

	if err != nil {
		t.Fatalf("contract initialization failed: %v", err)
	}

	if chaincode == nil {
		t.Fatal("chaincode initialization returned nil")
	}
}
