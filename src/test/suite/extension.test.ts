import * as assert from 'assert';
import * as vscode from 'vscode';

suite('Extension Test Suite', () => {
    test('Extension should be present', () => {
        assert.ok(vscode.extensions.getExtension('mojomast.decibella'));
    });

    test('Should activate', async () => {
        const ext = vscode.extensions.getExtension('mojomast.decibella');
        if (!ext) {
            assert.fail('Extension not found');
        }
        await ext.activate();
        assert.ok(ext.isActive);
    });
});
