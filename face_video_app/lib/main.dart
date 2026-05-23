import 'dart:convert';
import 'dart:io';

import 'package:file_picker/file_picker.dart';
import 'package:flutter/material.dart';
import 'package:http/http.dart' as http;

void main() {
  runApp(const FaceVideoApp());
}

class FaceVideoApp extends StatelessWidget {
  const FaceVideoApp({super.key});

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      debugShowCheckedModeBanner: false,
      title: 'Reconocimiento Facial',
      theme: ThemeData(
        colorScheme: ColorScheme.fromSeed(seedColor: const Color(0xFF176B87)),
        useMaterial3: true,
      ),
      home: const HomePage(),
    );
  }
}

class HomePage extends StatefulWidget {
  const HomePage({super.key});

  @override
  State<HomePage> createState() => _HomePageState();
}

class _HomePageState extends State<HomePage> {
  static const String _apiUrl = 'https://iafindhim2026.ngrok.dev';

  final TextEditingController _personLabelController = TextEditingController();
  final TextEditingController _personIdentifierController =
      TextEditingController();

  final List<PlatformFile> _images = [];
  PlatformFile? _video;
  bool _uploadingImages = false;
  bool _processingVideo = false;
  String _message = 'Selecciona fotos de referencia y luego sube un video.';
  Map<String, dynamic>? _lastResult;

  @override
  void dispose() {
    _personLabelController.dispose();
    _personIdentifierController.dispose();
    super.dispose();
  }

  Future<void> _pickImages() async {
    final result = await FilePicker.platform.pickFiles(
      allowMultiple: true,
      type: FileType.custom,
      allowedExtensions: const ['jpg', 'jpeg', 'png', 'webp'],
    );

    if (result == null) return;
    setState(() {
      _images
        ..clear()
        ..addAll(result.files.where((file) => file.path != null));
      _message = '${_images.length} foto(s) listas para enviar.';
    });
  }

  Future<void> _pickVideo() async {
    final result = await FilePicker.platform.pickFiles(
      type: FileType.custom,
      allowedExtensions: const ['mp4', 'mov', 'avi', 'mkv', 'webm'],
    );

    if (result == null || result.files.single.path == null) return;
    setState(() {
      _video = result.files.single;
      _message = 'Video seleccionado: ${_video!.name}';
    });
  }

  Future<void> _uploadImages() async {
    if (_images.isEmpty) {
      _showSnack('Selecciona al menos una foto.');
      return;
    }
    if (_personLabelController.text.trim().isEmpty) {
      _showSnack('Escribe el nombre completo.');
      return;
    }
    if (_personIdentifierController.text.trim().isEmpty) {
      _showSnack('Escribe el CUI.');
      return;
    }

    setState(() {
      _uploadingImages = true;
      _message = 'Subiendo fotos de referencia...';
      _lastResult = null;
    });

    try {
      final request = http.MultipartRequest(
        'POST',
        Uri.parse('$_apiUrl/reference-images'),
      );
      request.fields['label'] = _personLabelController.text.trim();
      request.fields['person_identifier'] = _personIdentifierController.text
          .trim();

      for (final image in _images) {
        request.files.add(
          await http.MultipartFile.fromPath('files', image.path!),
        );
      }

      final response = await request.send();
      final body = await response.stream.bytesToString();
      final data = jsonDecode(body) as Map<String, dynamic>;

      setState(() {
        _message = response.statusCode < 400
            ? 'Fotos guardadas: ${data['count']}'
            : 'Error: ${data['detail'] ?? body}';
        _lastResult = data;
      });
    } catch (error) {
      setState(() => _message = 'No se pudo conectar con el API: $error');
    } finally {
      setState(() => _uploadingImages = false);
    }
  }

  Future<void> _processVideo() async {
    if (_video == null) {
      _showSnack('Selecciona un video.');
      return;
    }

    setState(() {
      _processingVideo = true;
      _message = 'Procesando video. Esto puede tardar...';
      _lastResult = null;
    });

    try {
      final request = http.MultipartRequest(
        'POST',
        Uri.parse('$_apiUrl/compare-video'),
      );
      request.fields['frame_interval'] = '15';
      request.files.add(
        await http.MultipartFile.fromPath('video', _video!.path!),
      );

      final response = await request.send();
      final body = await response.stream.bytesToString();
      final data = jsonDecode(body) as Map<String, dynamic>;

      setState(() {
        _message = response.statusCode < 400
            ? _bestVideoMatchMessage(data)
            : 'Error: ${data['detail'] ?? body}';
        _lastResult = data;
      });
    } catch (error) {
      setState(() => _message = 'No se pudo conectar con el API: $error');
    } finally {
      setState(() => _processingVideo = false);
    }
  }

  void _showSnack(String text) {
    ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(text)));
  }

  String _bestVideoMatchMessage(Map<String, dynamic> data) {
    final matches = data['matches'];
    if (matches is! List || matches.isEmpty) {
      return 'No se encontraron coincidencias.';
    }

    double bestPercent = 0;
    double? bestDistance;
    String? bestPerson;
    for (final match in matches) {
      if (match is! Map) continue;
      final percentValue = match['confidence_percent'];
      final percent = percentValue is num
          ? percentValue.toDouble()
          : double.tryParse('$percentValue') ?? 0;
      if (percent < 20) continue;

      if (percent >= bestPercent) {
        bestPercent = percent;
        final distanceValue = match['distance'];
        bestDistance = distanceValue is num
            ? distanceValue.toDouble()
            : double.tryParse('$distanceValue');
        bestPerson = '${match['person_name'] ?? ''}'.trim();
      }
    }

    final distanceText = bestDistance == null
        ? 'Distancia: N/D'
        : 'Distancia: ${bestDistance.toStringAsFixed(4)}';

    if (bestPerson == null || bestPerson.isEmpty) {
      return bestPercent >= 20
          ? 'Porcentaje: ${bestPercent.toStringAsFixed(2)}% | $distanceText'
          : 'No se encontraron coincidencias mayores al 20%.';
    }

    return '$bestPerson | Porcentaje: ${bestPercent.toStringAsFixed(2)}% | $distanceText';
  }

  @override
  Widget build(BuildContext context) {
    return DefaultTabController(
      length: 2,
      child: Scaffold(
        appBar: AppBar(
          title: const Text('Buscador de personas'),
          bottom: const TabBar(
            tabs: [
              Tab(icon: Icon(Icons.photo_library_outlined), text: 'Fotos'),
              Tab(icon: Icon(Icons.video_file_outlined), text: 'Video'),
            ],
          ),
        ),
        body: SafeArea(
          child: Column(
            children: [
              const SizedBox(height: 16),
              Expanded(
                child: TabBarView(
                  children: [
                    _PhotosTab(
                      images: _images,
                      uploading: _uploadingImages,
                      labelController: _personLabelController,
                      identifierController: _personIdentifierController,
                      onPick: _pickImages,
                      onUpload: _uploadImages,
                    ),
                    _VideoTab(
                      video: _video,
                      processing: _processingVideo,
                      onPick: _pickVideo,
                      onProcess: _processVideo,
                    ),
                  ],
                ),
              ),
              _StatusPanel(message: _message, result: _lastResult),
            ],
          ),
        ),
      ),
    );
  }
}

class _PhotosTab extends StatelessWidget {
  const _PhotosTab({
    required this.images,
    required this.uploading,
    required this.labelController,
    required this.identifierController,
    required this.onPick,
    required this.onUpload,
  });

  final List<PlatformFile> images;
  final bool uploading;
  final TextEditingController labelController;
  final TextEditingController identifierController;
  final VoidCallback onPick;
  final VoidCallback onUpload;

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.symmetric(horizontal: 16),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          TextField(
            controller: labelController,
            decoration: const InputDecoration(
              border: OutlineInputBorder(),
              labelText: 'Nombre completo',
              prefixIcon: Icon(Icons.badge_outlined),
            ),
          ),
          const SizedBox(height: 12),
          TextField(
            controller: identifierController,
            keyboardType: TextInputType.number,
            decoration: const InputDecoration(
              border: OutlineInputBorder(),
              labelText: 'CUI',
              prefixIcon: Icon(Icons.credit_card_outlined),
            ),
          ),
          const SizedBox(height: 12),
          Row(
            children: [
              Expanded(
                child: FilledButton.icon(
                  onPressed: uploading ? null : onPick,
                  icon: const Icon(Icons.add_photo_alternate_outlined),
                  label: const Text('Elegir fotos'),
                ),
              ),
              const SizedBox(width: 12),
              Expanded(
                child: FilledButton.tonalIcon(
                  onPressed: uploading ? null : onUpload,
                  icon: uploading
                      ? const SizedBox(
                          width: 18,
                          height: 18,
                          child: CircularProgressIndicator(strokeWidth: 2),
                        )
                      : const Icon(Icons.cloud_upload_outlined),
                  label: const Text('Subir'),
                ),
              ),
            ],
          ),
          const SizedBox(height: 16),
          Expanded(
            child: images.isEmpty
                ? const _EmptyState(
                    icon: Icons.image_search,
                    text: 'Sin fotos seleccionadas',
                  )
                : GridView.builder(
                    itemCount: images.length,
                    gridDelegate:
                        const SliverGridDelegateWithMaxCrossAxisExtent(
                          maxCrossAxisExtent: 180,
                          crossAxisSpacing: 12,
                          mainAxisSpacing: 12,
                        ),
                    itemBuilder: (context, index) {
                      final image = images[index];
                      return ClipRRect(
                        borderRadius: BorderRadius.circular(8),
                        child: Image.file(
                          File(image.path!),
                          fit: BoxFit.cover,
                          errorBuilder: (context, error, stackTrace) =>
                              const ColoredBox(
                                color: Color(0xFFE8EEF1),
                                child: Icon(Icons.broken_image_outlined),
                              ),
                        ),
                      );
                    },
                  ),
          ),
        ],
      ),
    );
  }
}

class _VideoTab extends StatelessWidget {
  const _VideoTab({
    required this.video,
    required this.processing,
    required this.onPick,
    required this.onProcess,
  });

  final PlatformFile? video;
  final bool processing;
  final VoidCallback onPick;
  final VoidCallback onProcess;

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.symmetric(horizontal: 16),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Row(
            children: [
              Expanded(
                child: FilledButton.icon(
                  onPressed: processing ? null : onPick,
                  icon: const Icon(Icons.video_library_outlined),
                  label: const Text('Elegir video'),
                ),
              ),
              const SizedBox(width: 12),
              Expanded(
                child: FilledButton.tonalIcon(
                  onPressed: processing ? null : onProcess,
                  icon: processing
                      ? const SizedBox(
                          width: 18,
                          height: 18,
                          child: CircularProgressIndicator(strokeWidth: 2),
                        )
                      : const Icon(Icons.play_arrow_outlined),
                  label: const Text('Comparar'),
                ),
              ),
            ],
          ),
          const SizedBox(height: 16),
          Expanded(
            child: video == null
                ? const _EmptyState(
                    icon: Icons.movie_creation_outlined,
                    text: 'Sin video seleccionado',
                  )
                : Center(
                    child: ListTile(
                      leading: const Icon(Icons.video_file_outlined, size: 40),
                      title: Text(video!.name),
                      subtitle: Text(
                        '${(video!.size / (1024 * 1024)).toStringAsFixed(2)} MB',
                      ),
                    ),
                  ),
          ),
        ],
      ),
    );
  }
}

class _StatusPanel extends StatelessWidget {
  const _StatusPanel({required this.message, required this.result});

  final String message;
  final Map<String, dynamic>? result;

  @override
  Widget build(BuildContext context) {
    return Container(
      width: double.infinity,
      constraints: const BoxConstraints(maxHeight: 96),
      padding: const EdgeInsets.all(16),
      decoration: BoxDecoration(
        color: Theme.of(context).colorScheme.surfaceContainerHighest,
        border: Border(top: BorderSide(color: Theme.of(context).dividerColor)),
      ),
      child: SingleChildScrollView(
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(message, style: Theme.of(context).textTheme.titleSmall),
          ],
        ),
      ),
    );
  }
}

class _EmptyState extends StatelessWidget {
  const _EmptyState({required this.icon, required this.text});

  final IconData icon;
  final String text;

  @override
  Widget build(BuildContext context) {
    return Center(
      child: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          Icon(icon, size: 64, color: Theme.of(context).colorScheme.primary),
          const SizedBox(height: 12),
          Text(text),
        ],
      ),
    );
  }
}
