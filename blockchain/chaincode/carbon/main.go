package main

import (
	"log"

	"github.com/hyperledger/fabric-contract-api-go/v2/contractapi"
)

func main() {
	chaincode, err := contractapi.NewChaincode(&CarbonContract{})

	if err != nil {
		log.Fatalf("Cannot initialize carbon chaincode: %v", err)
	}

	if err := chaincode.Start(); err != nil {
		log.Fatalf("Cannot start carbon chaincode: %v", err)
	}
}
