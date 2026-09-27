import 'package:flutter/material.dart';
import 'package:geolocator/geolocator.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'sos_service.dart';

class SosPage extends StatefulWidget { const SosPage({super.key}); @override State<SosPage> createState() => _SosPageState(); }
class _SosPageState extends State<SosPage> {
  bool sending=false; String message=''; final service=SosService();
  Future<void> send() async {
    setState(()=>sending=true);
    try {
      final p=await Geolocator.getCurrentPosition();
      final deviceId=await const FlutterSecureStorage().read(key:'device_id_hash');
      if(deviceId==null) throw StateError('Start monitoring once to register this device.');
      final result=await service.create(deviceId:deviceId,lat:p.latitude,lon:p.longitude,trigger:'manual');
      setState(()=>message='SOS ${result['event_id_public']??''} status: ${result['status']}');
    } catch(e) { setState(()=>message='Failed: $e'); }
    finally { if(mounted) setState(()=>sending=false); }
  }
  @override Widget build(BuildContext c)=>Scaffold(appBar:AppBar(title:const Text('Emergency SOS')),body:Center(child:Padding(padding:const EdgeInsets.all(24),child:Column(mainAxisAlignment:MainAxisAlignment.center,children:[Container(width:220,height:220,decoration:BoxDecoration(shape:BoxShape.circle,color:Colors.red.withOpacity(.16),border:Border.all(color:Colors.red,width:2)),child:Center(child:FilledButton(onPressed:sending?null:send,style:FilledButton.styleFrom(backgroundColor:Colors.red,padding:const EdgeInsets.all(38),shape:const CircleBorder()),child:Text(sending?'...':'SOS',style:const TextStyle(fontSize:34,fontWeight:FontWeight.w900)))),),const SizedBox(height:24),const Text('Use only when you need emergency assistance',textAlign:TextAlign.center),if(message.isNotEmpty)Padding(padding:const EdgeInsets.only(top:20),child:Text(message,textAlign:TextAlign.center))]))));
}
