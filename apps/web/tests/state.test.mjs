import { test } from 'node:test'
import assert from 'node:assert/strict'
import { parseSection, parseTheme } from '../src/state.ts'

test('unknown and malformed routes fail safely to overview', () => {
  assert.equal(parseSection('#experiments'), 'experiments')
  assert.equal(parseSection('#unknown'), 'overview')
  assert.equal(parseSection('#<script>'), 'overview')
  assert.equal(parseSection(''), 'overview')
})

test('light theme requires an explicit preference', () => {
  assert.equal(parseTheme('dark'), 'dark')
  assert.equal(parseTheme('light'), 'light')
  assert.equal(parseTheme(null), 'dark')
  assert.equal(parseTheme('unknown'), 'dark')
})
