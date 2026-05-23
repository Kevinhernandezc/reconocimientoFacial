import 'package:face_video_app/main.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  testWidgets('shows the upload tabs', (WidgetTester tester) async {
    await tester.pumpWidget(const FaceVideoApp());

    expect(find.text('Comparador con DeepFace'), findsOneWidget);
    expect(find.text('Fotos'), findsOneWidget);
    expect(find.text('Video'), findsOneWidget);
    expect(find.byIcon(Icons.photo_library_outlined), findsOneWidget);
  });
}
