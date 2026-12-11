//go:build !unix

package main

// acquireInstanceLock на Windows — no-op (агент собирается и работает на Linux/Astra).
func acquireInstanceLock() (unlock func(), err error) {
	return func() {}, nil
}
