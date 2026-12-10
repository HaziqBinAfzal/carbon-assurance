package main

import (
	"fmt"

	"github.com/hyperledger/fabric-contract-api-go/contractapi"
)

func rolePermitted(
	assigned string,
	required string,
) bool {

	switch required {

	case "issuer", "verifier", "operator":

		return assigned == required

	default:

		return false
	}
}

func requireTransactionRole(
	ctx contractapi.TransactionContextInterface,
	required string,
) error {

	if _, err := callerMSP(ctx); err != nil {
		return err
	}

	// Existing administrators retain emergency and
	// maintenance access. Their keys are never supplied
	// to the application gateway.
	if requireAdmin(ctx) == nil {
		return nil
	}

	assigned, exists, err := ctx.GetClientIdentity().
		GetAttributeValue("carbon.role")

	if err != nil {

		return fmt.Errorf(
			"unable to validate transaction identity",
		)
	}

	if !exists || !rolePermitted(assigned, required) {

		return fmt.Errorf(
			"transaction role required: %s",
			required,
		)
	}

	return nil
}
