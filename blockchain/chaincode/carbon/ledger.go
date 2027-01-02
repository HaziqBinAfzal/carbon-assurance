package main

import (
	"encoding/json"
	"fmt"
	"time"

	"github.com/hyperledger/fabric-contract-api-go/v2/contractapi"
)

func ledgerKey(
	ctx contractapi.TransactionContextInterface,
	namespace string,
	attributes ...string,
) (string, error) {
	return ctx.GetStub().CreateCompositeKey(
		namespace,
		attributes,
	)
}

func readState[T any](
	ctx contractapi.TransactionContextInterface,
	key string,
) (*T, error) {
	data, err := ctx.GetStub().GetState(key)

	if err != nil {
		return nil, err
	}

	if data == nil {
		return nil, nil
	}

	var value T

	if err := json.Unmarshal(data, &value); err != nil {
		return nil, err
	}

	return &value, nil
}

func writeState(
	ctx contractapi.TransactionContextInterface,
	key string,
	value any,
) error {
	data, err := json.Marshal(value)

	if err != nil {
		return err
	}

	return ctx.GetStub().PutState(key, data)
}

func ensureAbsent(
	ctx contractapi.TransactionContextInterface,
	key string,
) error {
	data, err := ctx.GetStub().GetState(key)

	if err != nil {
		return err
	}

	if data != nil {
		return fmt.Errorf("ledger record already exists")
	}

	return nil
}

func transactionTime(
	ctx contractapi.TransactionContextInterface,
) (string, error) {
	timestamp, err := ctx.GetStub().GetTxTimestamp()

	if err != nil {
		return "", err
	}

	return time.Unix(
		timestamp.Seconds,
		int64(timestamp.Nanos),
	).UTC().Format(time.RFC3339Nano), nil
}
